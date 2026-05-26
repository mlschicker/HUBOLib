"""Parser for SCIP solver log files.

Same shape as :mod:`benchlib.hues_log` / :mod:`benchlib.qbpp_log`: per-log
header summary (``ScipRun``) plus an incumbent/bound trajectory ``progress``
DataFrame.

Log skeleton::

    presolving:
    ...
    presolved problem has 261 variables (25 bin, 0 int, 236 cont) and 237 constraints
    ...
     time | node  | left  |LP iter|LP it/n|mem/heur|mdpt |vars |cons |rows |cuts |sepa|confs|strbr|  dualbound   | primalbound  |  gap   | compl.
    t 0.0s|     1 |     0 |     0 |     - | trivial|   0 | 261 | 237 |   0 |   0 |  0 |   0 |   0 |-5.015607e+02 |-6.645767e+00 |7447.07%| unknown
    * 0.7s|    11 |    10 |  3903 | 171.8 |    LP  |  10 | 261 | 237 | 750 | 445 |  4 |   0 |  86 |-7.948535e+01 |-2.918731e+01 | 172.33%| unknown
    ...

    SCIP Status        : problem is solved [optimal solution found]
    Solving Time (sec) : 1.43
    Solving Nodes      : 606
    Primal Bound       : -3.89223661310622e+01 (10 solutions)
    Dual Bound         : -3.89223661310622e+01
    Gap                : 0.00 %
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd


_STATUS_RE = re.compile(r"SCIP Status\s*:\s*(.+)$")
_TIME_RE = re.compile(r"Solving Time \(sec\)\s*:\s*([\d.]+)")
_NODES_RE = re.compile(r"Solving Nodes\s*:\s*(\d+)")
_PRIMAL_RE = re.compile(r"Primal Bound\s*:\s*(-?[\d.eE+]+|inf|-inf)")
_DUAL_RE = re.compile(r"Dual Bound\s*:\s*(-?[\d.eE+]+|inf|-inf)")
_GAP_RE = re.compile(r"^Gap\s*:\s*(infinite|[+\-\d.eE]+)\s*%")
_PRESOLVED_RE = re.compile(
    r"presolved problem has\s+(\d+)\s+variables.*?(\d+)\s+constraints"
)
# Progress rows: optional marker char, time with optional ``s``, then ``|``…
_PROGRESS_RE = re.compile(r"^\s*([a-zA-Z*])?\s*([\d.]+)s\s*\|")


@dataclass
class ScipRun:
    instance: str
    log_path: Path
    n_vars: int = 0
    n_constraints: int = 0
    n_nodes: int = 0
    wall_time: float | None = None
    incumbent: float | None = None
    best_bound: float | None = None
    mip_gap: float | None = None  # fraction (matches Gurobi convention)
    tts_final: float | None = None
    status: str = "unknown"

    progress: pd.DataFrame = field(default_factory=pd.DataFrame)

    def as_row(self) -> dict[str, object]:
        return {
            "instance": self.instance,
            "n_vars": self.n_vars,
            "n_constraints": self.n_constraints,
            "n_nodes": self.n_nodes,
            "wall_time_s": self.wall_time,
            "tts_s": self.tts_final,
            "incumbent": self.incumbent,
            "best_bound": self.best_bound,
            "mip_gap": self.mip_gap,
            "status": self.status,
            "n_progress_steps": len(self.progress),
            "log_path": str(self.log_path),
        }


def _to_num(value: str) -> float | None:
    v = value.strip()
    if not v or v == "-":
        return None
    if v == "inf":
        return float("inf")
    if v == "-inf":
        return float("-inf")
    try:
        return float(v)
    except ValueError:
        return None


def _to_gap(value: str) -> float | None:
    """Parse a SCIP gap-percent token. Returns the fraction (e.g. 1198.07% -> 11.9807)."""

    v = value.strip().rstrip("%").strip()
    if not v or v in ("--", "Large"):
        return None
    if v == "infinite":
        return float("inf")
    try:
        return float(v) / 100.0
    except ValueError:
        return None


def _classify_status(raw: str) -> str:
    s = raw.lower()
    if "optimal solution found" in s:
        return "Optimal"
    if "time limit" in s:
        return "TimeLimit"
    if "node limit" in s:
        return "NodeLimit"
    if "gap limit" in s:
        return "GapLimit"
    if "memory limit" in s:
        return "MemLimit"
    if "infeasible" in s:
        return "Infeasible"
    return "Other"


def parse_scip_log(path: str | Path) -> ScipRun:
    p = Path(path)
    text = p.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    run = ScipRun(instance=p.stem, log_path=p)

    prog_time: list[float] = []
    prog_inc: list[float] = []
    prog_bb: list[float] = []
    prog_gap: list[float] = []
    prog_marker: list[str] = []

    for raw in lines:
        line = raw.rstrip()
        if not line:
            continue

        # ----- final summary block -----
        m = _STATUS_RE.search(line)
        if m:
            run.status = _classify_status(m.group(1))
            continue
        m = _TIME_RE.search(line)
        if m:
            try:
                run.wall_time = float(m.group(1))
            except ValueError:
                pass
            continue
        m = _NODES_RE.search(line)
        if m:
            try:
                run.n_nodes = int(m.group(1))
            except ValueError:
                pass
            continue
        m = _PRIMAL_RE.search(line)
        if m:
            run.incumbent = _to_num(m.group(1))
            continue
        m = _DUAL_RE.search(line)
        if m:
            run.best_bound = _to_num(m.group(1))
            continue
        m = _GAP_RE.search(line)
        if m:
            gap_tok = m.group(1)
            if gap_tok == "infinite":
                run.mip_gap = float("inf")
            else:
                try:
                    run.mip_gap = float(gap_tok) / 100.0
                except ValueError:
                    pass
            continue
        m = _PRESOLVED_RE.search(line)
        if m:
            try:
                run.n_vars = int(m.group(1))
                run.n_constraints = int(m.group(2))
            except ValueError:
                pass
            continue

        # ----- progress table rows -----
        m = _PROGRESS_RE.match(line)
        if not m:
            continue
        parts = line.split("|")
        # Need at least time/node/left/.../dualbound/primalbound/gap (17 cells +
        # an optional trailing "compl." column).
        if len(parts) < 17:
            continue
        try:
            t = float(m.group(2))
        except ValueError:
            continue
        marker = m.group(1) or ""
        db = _to_num(parts[14])
        pb = _to_num(parts[15])
        gap = _to_gap(parts[16])
        if pb is None and db is None:
            continue
        prog_time.append(t)
        prog_inc.append(pb if pb is not None else float("nan"))
        prog_bb.append(db if db is not None else float("nan"))
        prog_gap.append(gap if gap is not None else float("nan"))
        prog_marker.append(marker)

    run.progress = pd.DataFrame(
        {
            "time_s": prog_time,
            "incumbent": prog_inc,
            "best_bound": prog_bb,
            "gap_frac": prog_gap,
            "marker": prog_marker,
        }
    )

    # If the summary block is missing (log truncated mid-run), recover the
    # last known values from the progress trajectory.
    if not run.progress.empty:
        last = run.progress.iloc[-1]
        if run.wall_time is None:
            run.wall_time = float(last["time_s"])
        if run.incumbent is None and not pd.isna(last["incumbent"]):
            run.incumbent = float(last["incumbent"])
        if run.best_bound is None and not pd.isna(last["best_bound"]):
            run.best_bound = float(last["best_bound"])
        if run.mip_gap is None and not pd.isna(last["gap_frac"]):
            run.mip_gap = float(last["gap_frac"])

    # Time-to-best: earliest progress row whose primalbound matches the final
    # incumbent within a small relative tolerance.
    if run.incumbent is not None and not run.progress.empty:
        target = float(run.incumbent)
        tol = max(abs(target) * 1e-5, 1e-6)
        inc = run.progress.dropna(subset=["incumbent"])
        matches = inc[(inc["incumbent"] - target).abs() <= tol]
        if not matches.empty:
            run.tts_final = float(matches["time_s"].iloc[0])
        elif not inc.empty:
            run.tts_final = float(inc["time_s"].iloc[-1])

    # If SCIP reported a status but no explicit gap line, derive one.
    if run.mip_gap is None and run.incumbent is not None and run.best_bound is not None:
        denom = max(abs(run.incumbent), 1e-12)
        run.mip_gap = abs(run.incumbent - run.best_bound) / denom

    if run.status == "unknown":
        # Heuristic fallback if the summary block is missing.
        if not run.progress.empty:
            run.status = "TimeLimit"
        else:
            run.status = "Other"

    if run.tts_final is None and run.wall_time is not None and run.status == "Optimal":
        run.tts_final = run.wall_time

    # Tidy up NaN sentinel for inf bounds — keeps the parquet/CSV clean.
    if run.best_bound is not None and math.isinf(run.best_bound):
        run.best_bound = None
    if run.incumbent is not None and math.isinf(run.incumbent):
        run.incumbent = None

    return run


def get_dataframe(paths: list[str | Path]) -> pd.DataFrame:
    return pd.DataFrame([parse_scip_log(p).as_row() for p in paths])


def get_progress(paths: list[str | Path]) -> dict[str, pd.DataFrame]:
    return {parse_scip_log(p).instance: parse_scip_log(p).progress for p in paths}
