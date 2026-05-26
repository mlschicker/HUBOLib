"""Parser for FICO Xpress solver log files.

Same shape as :mod:`benchlib.scip_log`: per-log header summary (``XpressRun``)
plus an incumbent/bound trajectory ``progress`` DataFrame.

Xpress logs from ``xpress_nl.py`` look roughly like::

    OUTPUTLOG = 1
    THREADS = 96
    TIMELIMIT = 1800
    ...
    Minimizing MINLP <name> using up to 96 threads ...
    Original problem has:
             1 rows           27 cols            1 elements        25 entities
    ...
     *** Solution found:    -9.701080   Time:   0.01    Heuristic: U ***
    ...
     Its Type    BestSoln    BestBound   Sols    Add    Del     Gap     GInf   Time
       1  K     -9.701080  -175.660634      1    508    404   94.48%      25      0
    ...
        Node     BestSoln    BestBound   Sols Active  Depth     Gap     GInf   Time
           1   -21.930196  -141.682507      4      2      1   84.52%      26      1
    *    222   -29.644664   -93.078058      6    191     14   68.15%       0      1
    ...
     *** Search completed ***            # or *** Search unfinished ***  Time:  ...
    Final MINLP bound                     : -3.942415468544394e+01
      Number of solutions found / nodes   :        12 /      4649
      Solution time / primaldual integral :      3.87s/ 67.529808%
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd


# ----- summary-block regexes -------------------------------------------------

_FINAL_BOUND_RE = re.compile(
    r"^\s*Final MINLP bound\s*:\s*(-?[\d.eE+]+|inf|-inf)"
)
_NSOLS_NODES_RE = re.compile(
    r"^\s*Number of solutions found / nodes\s*:\s*(\d+)\s*/\s*(\d+)"
)
_SOLTIME_RE = re.compile(
    r"^\s*Solution time / primaldual integral\s*:\s*([\d.]+)s\s*/\s*([\d.]+)"
)
_SEARCH_DONE_RE = re.compile(r"\*\*\*\s*Search completed\s*\*\*\*")
_SEARCH_UNFINISHED_RE = re.compile(
    r"\*\*\*\s*Search unfinished\s*\*\*\*\s*Time:\s*([\d.]+)\s+Nodes:\s*(\d+)"
)
_STOPPING_RE = re.compile(
    r"^STOPPING\s*-\s*(\S+)\s*limit reached.*time=([\d.]+)"
)

# Original-problem dimensions (first occurrence — corresponds to the user model
# before Xpress's MINLP-to-MILP reformulation explodes the polynomial).
_ORIGINAL_DIMS_RE = re.compile(
    r"^\s*(\d+)\s+rows\s+(\d+)\s+cols\s+\d+\s+elements\s+(\d+)\s+entities"
)

# Heuristic solution lines: " *** Solution found:    -9.701080   Time:   0.01 ..."
_HEUR_SOL_RE = re.compile(
    r"\*\*\*\s*Solution found:\s*(-?[\d.eE+]+)\s+Time:\s*([\d.]+)"
)

# Progress rows from the root-cutting *and* tree-search tables. Both share:
#   [marker?] [iter/node-no?] BestSoln BestBound Sols <field4> <field5> Gap GInf Time
# Gap is usually "<num>%" but may be a bare number (e.g. Costas instances
# whose incumbent sits at zero make the relative gap blow up and Xpress drops
# the %). ``field4``/``field5`` are blank for ``d``/``c`` heuristic rows.
_NUM = r"-?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?"
_PROGRESS_RE = re.compile(
    rf"^\s*([a-zA-Z*])?\s*(\d+)?\s+({_NUM})\s+({_NUM})\s+(\d+)\s+.*?"
    rf"({_NUM})%?\s+\d+\s+(\d+(?:\.\d+)?)\s*$"
)


@dataclass
class XpressRun:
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


def parse_xpress_log(path: str | Path) -> XpressRun:
    p = Path(path)
    text = p.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    run = XpressRun(instance=p.stem, log_path=p)
    seen_orig_dims = False
    search_done = False
    search_unfinished = False
    stopping_hit = False

    prog_time: list[float] = []
    prog_inc: list[float] = []
    prog_bb: list[float] = []
    prog_gap: list[float] = []
    prog_marker: list[str] = []

    for raw in lines:
        line = raw.rstrip()
        if not line:
            continue

        # ----- terminal markers -------------------------------------------
        if _SEARCH_DONE_RE.search(line):
            search_done = True
            continue
        m = _SEARCH_UNFINISHED_RE.search(line)
        if m:
            search_unfinished = True
            try:
                run.wall_time = float(m.group(1))
                run.n_nodes = int(m.group(2))
            except ValueError:
                pass
            continue
        m = _STOPPING_RE.match(line)
        if m:
            stopping_hit = True
            try:
                run.wall_time = float(m.group(2))
            except ValueError:
                pass
            continue

        # ----- final summary block ----------------------------------------
        m = _FINAL_BOUND_RE.match(line)
        if m:
            run.best_bound = _to_num(m.group(1))
            continue
        m = _NSOLS_NODES_RE.match(line)
        if m:
            try:
                run.n_nodes = int(m.group(2))
            except ValueError:
                pass
            continue
        m = _SOLTIME_RE.match(line)
        if m:
            try:
                run.wall_time = float(m.group(1))
            except ValueError:
                pass
            continue

        # ----- problem dimensions (use the *first* occurrence: the
        # original, pre-reformulation problem). -------------------------
        if not seen_orig_dims:
            m = _ORIGINAL_DIMS_RE.match(line)
            if m:
                try:
                    run.n_constraints = int(m.group(1))
                    run.n_vars = int(m.group(3))
                except ValueError:
                    pass
                seen_orig_dims = True
                continue

        # ----- heuristic Solution-found banner ----------------------------
        m = _HEUR_SOL_RE.search(line)
        if m:
            try:
                inc = float(m.group(1))
                t = float(m.group(2))
            except ValueError:
                continue
            prog_time.append(t)
            prog_inc.append(inc)
            prog_bb.append(float("nan"))
            prog_gap.append(float("nan"))
            prog_marker.append("H")
            continue

        # ----- progress table rows ----------------------------------------
        if "Elapsed time" in line or "Heap usage" in line:
            continue
        m = _PROGRESS_RE.match(line)
        if not m:
            continue
        try:
            best_soln = float(m.group(3))
            best_bound = float(m.group(4))
            time_s = float(m.group(7))
        except ValueError:
            continue
        gap_tok = m.group(6)
        try:
            gap_frac = float(gap_tok) / 100.0
        except ValueError:
            gap_frac = float("nan")
        prog_time.append(time_s)
        prog_inc.append(best_soln)
        prog_bb.append(best_bound)
        prog_gap.append(gap_frac)
        prog_marker.append(m.group(1) or "")

    run.progress = pd.DataFrame(
        {
            "time_s": prog_time,
            "incumbent": prog_inc,
            "best_bound": prog_bb,
            "gap_frac": prog_gap,
            "marker": prog_marker,
        }
    )

    # Final incumbent: last finite primal value seen along the trajectory.
    if not run.progress.empty:
        inc_series = run.progress["incumbent"].dropna()
        if not inc_series.empty:
            run.incumbent = float(inc_series.iloc[-1])

    # Status classification — search-completed wins, then time-limit signals,
    # else best-effort fallback.
    if search_done:
        run.status = "Optimal"
    elif search_unfinished or stopping_hit:
        run.status = "TimeLimit"
    elif not run.progress.empty:
        run.status = "TimeLimit"  # log truncated mid-run
    else:
        run.status = "Other"

    # Derive mip_gap if not already known.
    if (
        run.mip_gap is None
        and run.incumbent is not None
        and run.best_bound is not None
    ):
        denom = max(abs(run.incumbent), 1e-12)
        run.mip_gap = abs(run.incumbent - run.best_bound) / denom

    # Time-to-best: earliest progress row whose incumbent matches the final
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

    if run.tts_final is None and run.wall_time is not None and run.status == "Optimal":
        run.tts_final = run.wall_time

    # Tidy up sentinel inf bounds — keeps the parquet/CSV clean.
    if run.best_bound is not None and math.isinf(run.best_bound):
        run.best_bound = None
    if run.incumbent is not None and math.isinf(run.incumbent):
        run.incumbent = None

    return run


def get_dataframe(paths: list[str | Path]) -> pd.DataFrame:
    return pd.DataFrame([parse_xpress_log(p).as_row() for p in paths])


def get_progress(paths: list[str | Path]) -> dict[str, pd.DataFrame]:
    return {parse_xpress_log(p).instance: parse_xpress_log(p).progress for p in paths}
