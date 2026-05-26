#!/usr/bin/env python3
"""Aggregate best-known solutions across all existing solver result dirs.

For every <repo>/results/<solver>/solutions/<instance>.sol, extract the
objective value and pick the minimum (best) per instance. Writes
misc/metrics/bks.csv with columns:

    instance, problem_repo, e_best, source_solver, n_sources, e_target

`e_target` equals `e_best` and is the value the heuristic-TTS experiment
treats as "the target". Override later if you want to use only
gurobi-proven optima.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

HUES_OBJ_RE = re.compile(r"^OBJECTIVE\s+(\S+)\s*$")
QBPP_OBJ_RE = re.compile(r"^#\s*energy\s*=\s*(\S+)\s*$")
GUROBI_OBJ_RE = re.compile(r"^#\s*Objective\s*[:=]\s*(\S+)\s*$", re.IGNORECASE)


def parse_objective(sol_path: Path) -> float | None:
    """Read first matching objective line; return None if unparseable."""
    try:
        with sol_path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                for rx in (HUES_OBJ_RE, QBPP_OBJ_RE, GUROBI_OBJ_RE):
                    m = rx.match(line.strip())
                    if m:
                        try:
                            return float(m.group(1))
                        except ValueError:
                            return None
    except OSError:
        return None
    return None


EXCLUDED_REPO_SUFFIXES: tuple[str, ...] = ("random-spin-glass",)


def _is_excluded_repo(name: str) -> bool:
    return any(name.endswith(suf) for suf in EXCLUDED_REPO_SUFFIXES)


def iter_problem_repos() -> list[Path]:
    return sorted(
        p for p in ROOT.iterdir()
        if p.is_dir() and p.name[:2].isdigit() and "-" in p.name
        and (p / "results").is_dir()
        and not _is_excluded_repo(p.name)
    )


def main() -> None:
    out_dir = ROOT / "misc" / "metrics"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_csv = out_dir / "bks.csv"

    bks: dict[tuple[str, str], dict] = {}

    for repo in iter_problem_repos():
        results = repo / "results"
        for solver_dir in sorted(results.iterdir()):
            sol_dir = solver_dir / "solutions"
            if not sol_dir.is_dir():
                continue
            for sol_path in sorted(sol_dir.glob("*.sol")):
                obj = parse_objective(sol_path)
                if obj is None:
                    continue
                key = (repo.name, sol_path.stem)
                entry = bks.get(key)
                if entry is None or obj < entry["e_best"]:
                    bks[key] = {
                        "instance": sol_path.stem,
                        "problem_repo": repo.name,
                        "e_best": obj,
                        "source_solver": solver_dir.name,
                        "n_sources": (entry["n_sources"] if entry else 0) + 1,
                    }
                else:
                    entry["n_sources"] += 1

    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "instance", "problem_repo", "e_best",
            "source_solver", "n_sources", "e_target",
        ])
        for entry in sorted(bks.values(), key=lambda r: (r["problem_repo"], r["instance"])):
            w.writerow([
                entry["instance"], entry["problem_repo"], f"{entry['e_best']:.12g}",
                entry["source_solver"], entry["n_sources"], f"{entry['e_best']:.12g}",
            ])

    print(f"wrote {out_csv} with {len(bks)} instances")


if __name__ == "__main__":
    main()
