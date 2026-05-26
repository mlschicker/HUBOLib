"""Parser for ``hues``/``hues`` runner log files.

Same shape as :mod:`benchlib.qbpp_log`: per-log header summary (``HuesRun``)
plus an incumbent trajectory ``progress`` DataFrame.

Log skeleton::

    [INFO] date/time : 2026-05-14 01:41:11 +02:00
    [INFO] hardware  : host=htc-cmp522, ..., cpu_model=Intel(R) ...
    [INFO] solver    : hues 0.1.0
    [INFO] command   : .../hues -t 1800 --bnb-threads 2 -l ... -s ... <instance>.hubo
    [INFO] instance: var_type=Spin  n_vars=30  n_terms=90  offset=0  coeff_type=f64
    ...
    [INFO] SA finished: status=completed, obj=-50.72510..., iters=..., time=0.008s, tts=0.000s
    [INFO] Tabu finished: status=completed, obj=-50.72510..., iters=..., time=0.060s, tts=0.000s
    [INFO] PT finished: status=time limit, obj=-51.67461..., iters=..., time=0.500s, swap_rate=0.120
    [INFO] warm-start incumbent: obj = -51.67461..., tts = 0.500s, solution = ...
    ...
    [INFO] │ event      │ explored │ frontier │ pruned   │ leaves   │ incumbent      │ best_bound     │ gap %    │ time(s) │
    [INFO] │ incumbent  │        9 │        9 │        0 │        2 │     -55.241401 │     -67.150371 │    17.73 │   3.193 │
    [INFO] │ final      │       24 │        0 │        0 │       16 │     -55.241401 │     -55.241401 │     0.00 │  20.905 │
    [INFO] parallel BnB finished: status=Optimal, time=20.905s, threads=2, ..., best_bound=-55.2414...
    [INFO] lifted solution: obj = -55.2414..., best_bound = -55.2414..., solution = ...
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd


_INSTANCE_RE = re.compile(
    r"instance:\s*var_type=(\S+)\s+n_vars=(\d+)\s+n_terms=(\d+)\s+offset=(\S+)"
)
_HW_RE = re.compile(r"host=([^,]+).*?cpu_model=(.+)$")
_TIME_LIMIT_RE = re.compile(r"-t\s+([\d.]+)")
_THREADS_RE = re.compile(r"--bnb-threads\s+(\d+)")
_INPUT_FILE_RE = re.compile(r"(\S+\.hubo)\s*$")
_BNB_FINISHED_RE = re.compile(
    r"parallel BnB finished:\s*status=(\w+).*?time=([\d.]+)s.*?threads=(\d+)"
)
_BNB_FINISHED_BB_RE = re.compile(r"best_bound=(-?[\d.eE+]+|inf|-inf)")
_BNB_EXPANSION_RE = re.compile(
    r"parallel BnB: expansion done —\s*(\d+)\s*seeds,\s*incumbent\s*=\s*(-?[\d.eE+]+)"
)
_LIFTED_RE = re.compile(
    r"lifted solution:\s*obj\s*=\s*(-?[\d.eE+]+).*?best_bound\s*=\s*(-?[\d.eE+]+|inf|-inf)"
)
_WARMSTART_FINAL_RE = re.compile(
    r"warm-start incumbent:\s*obj\s*=\s*(-?[\d.eE+]+),\s*tts\s*=\s*([\d.]+)s"
)
_HEUR_RE = re.compile(
    r"(SA|Tabu|PT)\s+finished:.*?obj=(-?[\d.eE+]+).*?time=([\d.]+)s(?:,\s*tts=([\d.]+)s)?"
)
# The Hues "Result" summary block printed at the end of the log uses
# "tts        : 0.500 s" — colon-separated, which lets us distinguish it from
# the heuristic-line ``tts=...`` form. This is the authoritative TTS Hues reports.
_RESULT_TTS_RE = re.compile(r"^tts\s*:\s*([\d.]+)\s*s\s*$")
_BNB_ROW_RE = re.compile(
    r"│\s*([\w-]+)\s*│\s*\d+\s*│\s*\d+\s*│\s*\d+\s*│\s*\d+\s*"
    r"│\s*(-?[\d.eE+]+|inf|-inf|n/a)\s*"
    r"│\s*(-?[\d.eE+]+|inf|-inf|n/a)\s*"
    r"│\s*([\d.]+|n/a)\s*"
    r"│\s*([\d.]+)\s*│"
)


@dataclass
class HuesRun:
    """Header-level summary of a single hues/hues run."""

    instance: str
    log_path: Path
    solver_version: str = ""
    var_type: str = ""
    n_vars: int = 0
    n_terms: int = 0
    offset: float = 0.0
    date: str = ""
    host: str = ""
    cpu_model: str = ""
    threads: int = 0
    time_limit: float | None = None

    # Final / best-known values
    incumbent: float | None = None
    best_bound: float | None = None
    wall_time: float | None = None
    tts_final: float | None = None
    status: str = "unknown"  # "Optimal" | "TimeLimit" | "unknown"

    progress: pd.DataFrame = field(default_factory=pd.DataFrame)

    def as_row(self) -> dict[str, object]:
        return {
            "instance": self.instance,
            "solver_version": self.solver_version,
            "var_type": self.var_type,
            "n_vars": self.n_vars,
            "n_terms": self.n_terms,
            "offset": self.offset,
            "threads": self.threads,
            "time_limit_s": self.time_limit,
            "incumbent": self.incumbent,
            "best_bound": self.best_bound,
            "wall_time_s": self.wall_time,
            "tts_s": self.tts_final,
            "status": self.status,
            "n_progress_steps": len(self.progress),
            "host": self.host,
            "cpu_model": self.cpu_model,
            "date": self.date,
            "log_path": str(self.log_path),
        }


def _to_float(value: str) -> float:
    """Tolerate ``inf`` / ``-inf`` / ``n/a`` tokens from the BnB table."""

    v = value.strip()
    if v == "inf":
        return float("inf")
    if v == "-inf":
        return float("-inf")
    if v == "n/a":
        return float("nan")
    return float(v)


def _strip_info(line: str) -> str:
    """Drop the leading ``[INFO] `` (or similar level) prefix."""

    s = line.lstrip()
    if s.startswith("["):
        end = s.find("]")
        if end >= 0:
            return s[end + 1 :].strip()
    return s


def parse_hues_log(path: str | Path) -> HuesRun:
    """Parse one hues log file.

    Returns a ``HuesRun``. If no ``parallel BnB finished: status=Optimal`` line
    is present, ``status`` is set to ``"TimeLimit"`` (matches the qbpp logs'
    convention). Wall time / incumbent / best bound then fall back to the last
    observed BnB-table row or warm-start values.
    """

    p = Path(path)
    text = p.read_text(encoding="utf-8", errors="replace")

    run = HuesRun(instance=p.stem, log_path=p)

    prog_time: list[float] = []
    prog_inc: list[float] = []
    prog_bb: list[float] = []
    prog_gap: list[float] = []
    prog_event: list[str] = []
    prog_source: list[str] = []

    saw_optimal = False
    saw_lifted = False
    saw_zero_seed_expansion = False
    saw_finish_signal = False  # any sign the solver completed cleanly
    heuristic_max_time: float = 0.0

    for raw in text.splitlines():
        msg = _strip_info(raw.rstrip())
        if not msg:
            continue

        # ----- header block -----
        if msg.startswith("date/time"):
            run.date = msg.split(":", 1)[1].strip()
            continue

        if msg.startswith("hardware"):
            m = _HW_RE.search(msg)
            if m:
                run.host = m.group(1).strip()
                run.cpu_model = m.group(2).strip()
            continue

        if msg.startswith("solver"):
            run.solver_version = msg.split(":", 1)[1].strip()
            continue

        if msg.startswith("command"):
            cmd = msg.split(":", 1)[1].strip()
            tl = _TIME_LIMIT_RE.search(cmd)
            if tl:
                run.time_limit = float(tl.group(1))
            th = _THREADS_RE.search(cmd)
            if th:
                run.threads = int(th.group(1))
            inp = _INPUT_FILE_RE.search(cmd)
            if inp:
                run.instance = Path(inp.group(1)).stem
            continue

        m = _INSTANCE_RE.search(msg)
        if m:
            run.var_type = m.group(1).upper()
            run.n_vars = int(m.group(2))
            run.n_terms = int(m.group(3))
            try:
                run.offset = float(m.group(4))
            except ValueError:
                pass
            continue

        # ----- heuristic warm-start trajectory -----
        m = _HEUR_RE.search(msg)
        if m:
            stage, obj, t, tts = m.group(1), float(m.group(2)), float(m.group(3)), m.group(4)
            t_eff = float(tts) if tts is not None else t
            heuristic_max_time = max(heuristic_max_time, t)
            prog_time.append(t_eff)
            prog_inc.append(obj)
            prog_bb.append(float("nan"))
            prog_gap.append(float("nan"))
            prog_event.append(stage)
            prog_source.append("warm-start")
            continue

        m = _WARMSTART_FINAL_RE.search(msg)
        if m:
            obj, tts = float(m.group(1)), float(m.group(2))
            # Record it; later BnB entries override.
            run.incumbent = obj
            run.tts_final = tts
            heuristic_max_time = max(heuristic_max_time, tts)
            prog_time.append(tts)
            prog_inc.append(obj)
            prog_bb.append(float("nan"))
            prog_gap.append(float("nan"))
            prog_event.append("warm-start")
            prog_source.append("warm-start")
            continue

        # ----- BnB table rows -----
        m = _BNB_ROW_RE.search(msg)
        if m:
            event = m.group(1)
            try:
                inc = _to_float(m.group(2))
                bb = _to_float(m.group(3))
                gap = _to_float(m.group(4))
                t = float(m.group(5))
            except ValueError:
                continue
            prog_time.append(t)
            prog_inc.append(inc)
            prog_bb.append(bb)
            prog_gap.append(gap)
            prog_event.append(event)
            prog_source.append("bnb")
            # Don't overwrite the running incumbent with NaN from rows like
            # ``root-lb`` that only report a bound.
            if not math.isnan(inc):
                run.incumbent = inc
            if not math.isnan(bb):
                run.best_bound = bb
            run.wall_time = t
            if event == "incumbent":
                run.tts_final = t
            continue

        # ----- terminal status lines -----
        m = _BNB_EXPANSION_RE.search(msg)
        if m:
            seeds = int(m.group(1))
            try:
                run.incumbent = float(m.group(2))
            except ValueError:
                pass
            if seeds == 0:
                # BnB had nothing to explore — heuristics already solved it.
                saw_zero_seed_expansion = True
                saw_finish_signal = True
            continue

        m = _BNB_FINISHED_RE.search(msg)
        if m:
            status = m.group(1)
            run.wall_time = float(m.group(2))
            run.threads = int(m.group(3))
            saw_finish_signal = True
            if status.lower() == "optimal":
                saw_optimal = True
            bb = _BNB_FINISHED_BB_RE.search(msg)
            if bb:
                try:
                    run.best_bound = _to_float(bb.group(1))
                except ValueError:
                    pass
            continue

        m = _LIFTED_RE.search(msg)
        if m:
            try:
                run.incumbent = float(m.group(1))
                run.best_bound = _to_float(m.group(2))
            except ValueError:
                pass
            saw_lifted = True
            saw_finish_signal = True
            continue

        # Hues's end-of-run summary reports the authoritative TTS — overrides
        # any earlier per-event guess (warm-start lines, BnB ``incumbent`` rows).
        m = _RESULT_TTS_RE.match(msg)
        if m:
            try:
                run.tts_final = float(m.group(1))
            except ValueError:
                pass
            continue

    run.progress = pd.DataFrame(
        {
            "time_s": prog_time,
            "incumbent": prog_inc,
            "best_bound": prog_bb,
            "gap_pct": prog_gap,
            "event": prog_event,
            "source": prog_source,
        }
    )

    # Status: explicit "parallel BnB finished: status=Optimal", or a lifted
    # solution whose obj matches its bound (within floating-point tolerance),
    # or an expansion that produced zero seeds (heuristic already proved
    # optimality).
    if saw_optimal:
        run.status = "Optimal"
    elif saw_lifted and _matches(run.incumbent, run.best_bound):
        run.status = "Optimal"
    elif saw_zero_seed_expansion and saw_lifted:
        run.status = "Optimal"
    else:
        run.status = "TimeLimit"

    # OOM / external kill: a clean time-limit run always emits a finishing
    # signal (``parallel BnB finished``, ``lifted solution``, or a zero-seed
    # expansion). When none of those appear AND the last observed wall time is
    # well below the configured ``-t`` limit, the process was killed mid-search
    # (typically by the OOM killer or SLURM walltime/memory cap). Flag those
    # runs as ``Killed`` so the tables can mark them distinctly rather than
    # silently passing them off as a clean time-limit hit at e.g. 383s.
    if (
        run.status == "TimeLimit"
        and not saw_finish_signal
        and not run.progress.empty
        and run.wall_time is not None
        and run.time_limit is not None
        and run.wall_time < 0.9 * run.time_limit
    ):
        run.status = "Killed"

    # Wall time fallback: if the solver clearly finished but the BnB-finished
    # line is missing (no table emitted because BnB never ran), use the longest
    # heuristic phase as a best-effort wall time. For truly-truncated runs
    # (no finishing signal at all), leave wall_time as None so the cactus plot
    # skips the row.
    if run.wall_time is None and saw_finish_signal and heuristic_max_time > 0:
        run.wall_time = heuristic_max_time
    if run.tts_final is None and run.wall_time is not None:
        run.tts_final = run.wall_time

    return run


def _matches(a: float | None, b: float | None, rtol: float = 1e-6, atol: float = 1e-6) -> bool:
    if a is None or b is None:
        return False
    import math

    if math.isinf(a) or math.isinf(b) or math.isnan(a) or math.isnan(b):
        return False
    return abs(a - b) <= atol + rtol * max(abs(a), abs(b))


def get_dataframe(paths: list[str | Path]) -> pd.DataFrame:
    """``gurobi_logtools.get_dataframe``-style summary across logs."""

    return pd.DataFrame([parse_hues_log(p).as_row() for p in paths])


def get_progress(paths: list[str | Path]) -> dict[str, pd.DataFrame]:
    """Per-log incumbent trajectory, keyed by instance name."""

    out: dict[str, pd.DataFrame] = {}
    for p in paths:
        run = parse_hues_log(p)
        out[run.instance] = run.progress
    return out
