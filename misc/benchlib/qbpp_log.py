"""Parser for QBPP runner log files.

Mirrors the spirit of ``gurobi-logtools``: a single log file is reduced to a
header summary (``QbppRun``) plus an incumbent trajectory (``progress``).
The trajectory rows are ``(tts, energy_scaled, energy)`` tuples.

Log shape (see ``run_qbpp.sh`` + ``qbpp_runner``)::

    === Run environment ===
    Date:        2026-05-13 22:33:56 +0200
    Host:        htc-gpu114.zib.de
    QUBO++ ver:  2026.05.09
    CPU:
      Model name:                              AMD EPYC 9335 32-Core Processor
      ...

    === QBPP HUBO Runner ===
    File:        ./.../pspin_n045_p03_m135_s05.hubo
    Solver:      exhaustive
    ...

    Variables:   45
    Terms:       135
    Var type:    SPIN (s_i = 2*x_i - 1)
    Offset:      0

    Scaling coefficients by 100000000 for integer arithmetic
    ...
    TTS = 0.004s Energy = 904707109
    ...

    === Result ===          # only when the solver finished within the limit
    Incumbent:   -38.922366
    Wall time:   3.439s
    TTS:         0.012s
    Solution:    [...]
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd


_TTS_RE = re.compile(r"TTS\s*=\s*([0-9.eE+-]+)s\s+Energy\s*=\s*(-?\d+)")
_SCALE_RE = re.compile(r"Scaling coefficients by\s+(\d+)")
_KV_RE = re.compile(r"^([A-Za-z][A-Za-z +.()/]*?):\s+(.+?)\s*$")


@dataclass
class QbppRun:
    """Header-level summary of a single QBPP run."""

    instance: str
    log_path: Path
    solver: str = ""
    var_type: str = ""
    n_vars: int = 0
    n_terms: int = 0
    offset: float = 0.0
    scaling: float = 1.0
    date: str = ""
    host: str = ""
    cpu_model: str = ""
    qbpp_version: str = ""

    # Final / best-known values
    incumbent: float | None = None  # objective in original (unscaled) units
    wall_time: float | None = None  # total wall time (s) when reported
    tts_final: float | None = None  # time-to-best-solution (s)
    status: str = "unknown"  # "Optimal" | "TimeLimit" | "unknown"

    progress: pd.DataFrame = field(default_factory=pd.DataFrame)

    def as_row(self) -> dict[str, object]:
        return {
            "instance": self.instance,
            "solver": self.solver,
            "var_type": self.var_type,
            "n_vars": self.n_vars,
            "n_terms": self.n_terms,
            "offset": self.offset,
            "scaling": self.scaling,
            "incumbent": self.incumbent,
            "wall_time_s": self.wall_time,
            "tts_s": self.tts_final,
            "status": self.status,
            "n_progress_steps": len(self.progress),
            "host": self.host,
            "cpu_model": self.cpu_model,
            "qbpp_version": self.qbpp_version,
            "date": self.date,
            "log_path": str(self.log_path),
        }


def _strip_kv(line: str) -> tuple[str, str] | None:
    m = _KV_RE.match(line)
    if not m:
        return None
    return m.group(1).strip(), m.group(2).strip()


def parse_qbpp_log(path: str | Path) -> QbppRun:
    """Parse one QBPP log file.

    Returns a ``QbppRun``. If the run did not finish (``=== Result ===`` block
    missing), ``status`` is set to ``"TimeLimit"``, ``wall_time`` falls back to
    the last TTS, and ``incumbent`` falls back to the last scaled energy.
    """

    p = Path(path)
    text = p.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    run = QbppRun(instance=p.stem, log_path=p)

    progress_tts: list[float] = []
    progress_e_scaled: list[int] = []

    saw_result_block = False
    saw_solution_line = False
    in_cpu_block = False

    for raw in lines:
        line = raw.rstrip()
        stripped = line.strip()

        # Convergence trajectory.
        m = _TTS_RE.search(stripped)
        if m:
            progress_tts.append(float(m.group(1)))
            progress_e_scaled.append(int(m.group(2)))
            in_cpu_block = False
            continue

        # Integer scaling factor used by qbpp.
        m = _SCALE_RE.search(stripped)
        if m:
            run.scaling = float(m.group(1))
            continue

        if stripped.startswith("=== Result"):
            saw_result_block = True
            in_cpu_block = False
            continue
        if stripped.startswith("Solution:"):
            saw_solution_line = True
            # fall through so the generic KV parser picks up other "Foo: bar"
            # lines later in the same iteration won't run, but the `continue`
            # below ends the iteration here.
            continue

        if stripped == "CPU:":
            in_cpu_block = True
            continue
        if stripped == "GPU:" or stripped.startswith("==="):
            in_cpu_block = False

        kv = _strip_kv(stripped)
        if kv is None:
            continue
        key, value = kv

        if in_cpu_block and key == "Model name":
            run.cpu_model = value
            continue

        if key == "File":
            # File contains the instance path; instance name is stem of .hubo.
            run.instance = Path(value).stem
        elif key == "Solver":
            run.solver = value
        elif key == "Var type":
            run.var_type = value.split()[0]  # "SPIN (s_i=...)" -> "SPIN"
        elif key == "Variables":
            run.n_vars = int(value)
        elif key == "Terms":
            run.n_terms = int(value)
        elif key == "Offset":
            try:
                run.offset = float(value)
            except ValueError:
                pass
        elif key == "Date":
            run.date = value
        elif key == "Host":
            run.host = value
        elif key == "QUBO++ ver":
            run.qbpp_version = value
        elif key == "Incumbent":
            try:
                run.incumbent = float(value)
            except ValueError:
                pass
        elif key == "Wall time":
            run.wall_time = _parse_seconds(value)
        elif key == "TTS":
            run.tts_final = _parse_seconds(value)

    run.progress = pd.DataFrame(
        {
            "tts_s": progress_tts,
            "energy_scaled": progress_e_scaled,
        }
    )
    if not run.progress.empty:
        run.progress["energy"] = run.progress["energy_scaled"] / run.scaling

    # A Result block alone does not prove optimality: QBPP's exhaustive solver
    # will sometimes emit one with a best-found incumbent even when it bailed
    # out early (e.g. costas_n09 has 81 variables = above the practical 2^n
    # enumeration ceiling and the run stops in ~3s without an actual
    # `Solution:` line). Treat the run as Optimal only when *both* the Result
    # block and the final `Solution:` line are present.
    if saw_result_block and saw_solution_line:
        run.status = "Optimal"
        if run.incumbent is None and not run.progress.empty:
            run.incumbent = float(run.progress["energy"].iloc[-1])
    else:
        run.status = "TimeLimit"
        if not run.progress.empty:
            # Prefer the Result-block incumbent (unscaled) when QBPP printed
            # one, else fall back to the last scaled-progress reading.
            if run.incumbent is None:
                run.incumbent = float(run.progress["energy"].iloc[-1])
            if run.tts_final is None:
                run.tts_final = float(run.progress["tts_s"].iloc[-1])

    return run


def _parse_seconds(value: str) -> float | None:
    """``"3.439s"`` or ``"3.439"`` -> ``3.439``."""

    s = value.strip().rstrip("s").strip()
    try:
        return float(s)
    except ValueError:
        return None


def get_dataframe(paths: list[str | Path]) -> pd.DataFrame:
    """``gurobi_logtools.get_dataframe``-style summary across logs."""

    return pd.DataFrame([parse_qbpp_log(p).as_row() for p in paths])


def get_progress(paths: list[str | Path]) -> dict[str, pd.DataFrame]:
    """Per-log incumbent trajectory, keyed by instance name."""

    out: dict[str, pd.DataFrame] = {}
    for p in paths:
        run = parse_qbpp_log(p)
        out[run.instance] = run.progress
    return out
