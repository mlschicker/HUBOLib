#!/usr/bin/env python3
"""Build the slurm tasklist for run_heuristics_tts.sh.

Reads misc/metrics/bks.csv, then writes one tab-separated line per
(method, instance) covering 4 methods × len(bks):

    METHOD<TAB>PROBLEM_REPO<TAB>INSTANCE<TAB>E_TARGET<TAB>HUBO_PATH

Output goes to misc/metrics/heuristic_tasklist.tsv. The slurm script
picks one row by SLURM_ARRAY_TASK_ID.
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BKS_CSV = ROOT / "misc" / "metrics" / "bks.csv"
OUT_TSV = ROOT / "misc" / "metrics" / "heuristic_tasklist.tsv"

METHODS = ("sa", "tabu", "pt", "abs3")


def find_hubo(repo: str, instance: str) -> Path | None:
    for kind in ("spin", "hubo"):
        cand = ROOT / repo / "models" / kind / "instances" / f"{instance}.hubo"
        if cand.exists():
            return cand
    return None


def main() -> None:
    rows = []
    missing_hubo = 0
    with BKS_CSV.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            hubo = find_hubo(r["problem_repo"], r["instance"])
            if hubo is None:
                missing_hubo += 1
                continue
            for method in METHODS:
                rows.append((method, r["problem_repo"], r["instance"],
                             r["e_target"], str(hubo)))

    with OUT_TSV.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write("\t".join(row) + "\n")

    print(f"wrote {OUT_TSV} with {len(rows)} tasks "
          f"({len(rows)//len(METHODS)} instances × {len(METHODS)} methods)")
    if missing_hubo:
        print(f"warning: {missing_hubo} bks rows had no .hubo file on disk")


if __name__ == "__main__":
    main()
