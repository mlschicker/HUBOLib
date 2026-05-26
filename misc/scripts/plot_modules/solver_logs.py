"""Collect per-solver run results from ``<repo>/results/<solver>/logs`` into
pandas DataFrames. Each :func:`collect_*` returns one row per instance with
the canonical schema ``(instance, problem_repo, wall_time_s, tts_s, status,
incumbent, best_bound, ...)`` so downstream plots can merge across solvers
purely on ``(instance, problem_repo)``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

# benchlib lives under <repo>/misc/benchlib; add the parent dir to sys.path.
_REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO_ROOT / "misc"))

from benchlib.hues_log import parse_hues_log  # noqa: E402
from benchlib.qbpp_log import parse_qbpp_log  # noqa: E402
from benchlib.scip_log import parse_scip_log  # noqa: E402
from benchlib.xpress_log import parse_xpress_log  # noqa: E402


# ---------------------------------------------------------------------------
# Repo discovery
# ---------------------------------------------------------------------------

# Solvers we know how to parse — used to identify "problem repos" that have
# any solver output at all.
SOLVER_DIRS = ("qbpp", "gurobi", "hues", "hues_sg", "scip", "xpress")

# Repos to exclude from any aggregation (kept on disk for reference only).
EXCLUDED_REPO_SUFFIXES: tuple[str, ...] = ("random-spin-glass",)


def _is_excluded_repo(name: str) -> bool:
    return any(name.endswith(suf) for suf in EXCLUDED_REPO_SUFFIXES)


def discover_repos(root: Path) -> list[Path]:
    """All ``NN-*`` problem repos that have a results dir for *any* solver."""
    return sorted(
        p
        for p in root.iterdir()
        if p.is_dir()
        and p.name[:2].isdigit()
        and "-" in p.name
        and not _is_excluded_repo(p.name)
        and any((p / "results" / solver / "logs").is_dir() for solver in SOLVER_DIRS)
    )


# ---------------------------------------------------------------------------
# Per-solver collection
# ---------------------------------------------------------------------------

def collect_qbpp(repos: list[Path]) -> pd.DataFrame:
    rows: list[dict] = []
    for repo in repos:
        log_dir = repo / "results" / "qbpp" / "logs"
        if not log_dir.is_dir():
            continue
        for log in sorted(log_dir.glob("*.log")):
            run = parse_qbpp_log(log)
            row = run.as_row()
            row["problem_repo"] = repo.name
            rows.append(row)
    return pd.DataFrame(rows)


def collect_hues(repos: list[Path]) -> pd.DataFrame:
    return _collect_hues_from(repos, "hues")


def collect_hues_sg(repos: list[Path]) -> pd.DataFrame:
    """Parse subgradient-bound HUES logs from ``<repo>/results/hues_sg/logs``."""
    return _collect_hues_from(repos, "hues_sg")


def _collect_hues_from(repos: list[Path], subdir: str) -> pd.DataFrame:
    rows: list[dict] = []
    for repo in repos:
        log_dir = repo / "results" / subdir / "logs"
        if not log_dir.is_dir():
            continue
        for log in sorted(log_dir.glob("*.log")):
            run = parse_hues_log(log)
            row = run.as_row()
            row["problem_repo"] = repo.name
            rows.append(row)
    return pd.DataFrame(rows)


def collect_scip(repos: list[Path]) -> pd.DataFrame:
    return _collect_scip_from(repos, "scip")


def collect_scip_spin(repos: list[Path]) -> pd.DataFrame:
    """Parse spin-formulation SCIP logs from ``<repo>/results/scip_spin/logs``."""
    return _collect_scip_from(repos, "scip_spin")


def _collect_scip_from(repos: list[Path], subdir: str) -> pd.DataFrame:
    rows: list[dict] = []
    for repo in repos:
        log_dir = repo / "results" / subdir / "logs"
        if not log_dir.is_dir():
            continue
        for log in sorted(log_dir.glob("*.log")):
            run = parse_scip_log(log)
            row = run.as_row()
            row["problem_repo"] = repo.name
            rows.append(row)
    return pd.DataFrame(rows)


def collect_xpress(repos: list[Path]) -> pd.DataFrame:
    return _collect_xpress_from(repos, "xpress")


def collect_xpress_spin(repos: list[Path]) -> pd.DataFrame:
    """Parse spin-formulation Xpress logs from ``<repo>/results/xpress_spin/logs``."""
    return _collect_xpress_from(repos, "xpress_spin")


def _collect_xpress_from(repos: list[Path], subdir: str) -> pd.DataFrame:
    rows: list[dict] = []
    for repo in repos:
        log_dir = repo / "results" / subdir / "logs"
        if not log_dir.is_dir():
            continue
        for log in sorted(log_dir.glob("*.log")):
            run = parse_xpress_log(log)
            row = run.as_row()
            row["problem_repo"] = repo.name
            rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Gurobi: gurobi-logtools parses the log file directly
# ---------------------------------------------------------------------------

def _gurobi_tts(nodelog: pd.DataFrame, final_obj: float | None = None) -> float | None:
    """Wall time at which Gurobi first reached its best incumbent.

    Gurobi's nodelog prints incumbents rounded to ~6 significant digits while
    the final objective (the proved optimum) is reported at full precision in
    the summary. Match the nodelog rows against ``final_obj`` within a small
    relative tolerance so a row whose displayed value rounds to the optimum is
    accepted as the first attainment of the best incumbent. Falls back to the
    nodelog's last incumbent if ``final_obj`` is not supplied.
    """
    if nodelog is None or nodelog.empty:
        return None
    if "Incumbent" not in nodelog.columns or "Time" not in nodelog.columns:
        return None
    inc = nodelog.dropna(subset=["Incumbent"])
    if inc.empty:
        return None
    target = final_obj
    if target is None or pd.isna(target):
        target = float(inc["Incumbent"].iloc[-1])
    target = float(target)
    tol = max(abs(target) * 1e-5, 1e-6)
    matches = inc[(inc["Incumbent"] - target).abs() <= tol]
    if matches.empty:
        return float(inc["Time"].iloc[-1])
    return float(matches["Time"].iloc[0])


def _collect_gurobi_from(
    repos: list[Path],
    subdir: str,
    time_limit_fallback: float,
    label: str,
) -> pd.DataFrame:
    """Parse Gurobi logs under ``<repo>/results/<subdir>/logs`` via gurobi_logtools."""
    try:
        import gurobi_logtools as glt
    except ImportError:
        print(f"gurobi-logtools not installed — skipping {label} summary.")
        return pd.DataFrame()

    rows: list[dict] = []
    for repo in repos:
        log_dir = repo / "results" / subdir / "logs"
        if not log_dir.is_dir():
            continue
        for log in sorted(log_dir.glob("*.log")):
            try:
                result = glt.parse(str(log))
                df = result.summary()
                nodelog = result.progress("nodelog")
            except Exception as exc:  # noqa: BLE001
                print(f"  ! failed to parse {log}: {exc}")
                continue
            if df.empty:
                continue
            r = df.iloc[0].to_dict()
            runtime = r.get("Runtime")
            status = r.get("Status", "")
            tts = _gurobi_tts(nodelog, final_obj=r.get("ObjVal"))
            rows.append(
                {
                    "instance": log.stem,
                    "problem_repo": repo.name,
                    "wall_time_s": float(runtime) if runtime is not None else time_limit_fallback,
                    "tts_s": tts,
                    "status": str(status),
                    "incumbent": r.get("ObjVal"),
                    "best_bound": r.get("ObjBound"),
                    "mip_gap": r.get("MIPGap"),
                    "n_vars": r.get("NumVars"),
                    "log_path": str(log),
                }
            )
    return pd.DataFrame(rows)


def collect_gurobi(repos: list[Path], time_limit_fallback: float = 1800.0) -> pd.DataFrame:
    """Parse standard Gurobi logs from ``<repo>/results/gurobi/logs``."""
    return _collect_gurobi_from(repos, "gurobi", time_limit_fallback, "Gurobi")


def collect_gurobi_spin(repos: list[Path], time_limit_fallback: float = 1800.0) -> pd.DataFrame:
    """Parse spin-formulation Gurobi logs from ``<repo>/results/gurobi_spin/logs``."""
    return _collect_gurobi_from(repos, "gurobi_spin", time_limit_fallback, "Gurobi-spin")
