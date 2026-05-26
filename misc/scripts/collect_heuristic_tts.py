#!/usr/bin/env python3
"""Aggregate heuristic-TTS runs into one CSV.

For every per-seed log under <repo>/results/heuristics_tts/<method>/logs/,
extract the final objective. Group by (problem_repo, instance, method),
compute P_hit (fraction of seeds with obj <= e_target + EPSILON), the
Wilson 95% lower bound on P_hit, and TTS_99 via

    TTS_99 = t_run * ln(1 - p_target) / ln(1 - P_hit_LCB)

with p_target = 0.99 and t_run = TIME_LIMIT. Writes
misc/metrics/heuristics_tts.csv.

For the LCB:
  P_hit = 0 / N         -> LCB = 0, TTS_99 = inf
  P_hit = 1 (k = N)     -> LCB = 1 / (1 + z^2/N), still finite
  otherwise             -> Wilson 95% LCB
"""

from __future__ import annotations

import csv
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BKS_CSV = ROOT / "misc" / "metrics" / "bks.csv"
OUT_CSV = ROOT / "misc" / "metrics" / "heuristics_tts.csv"

TIME_LIMIT = 1.0
P_TARGET = 0.99
EPSILON = 1e-4
Z_95 = 1.959963984540054  # two-sided 95% normal quantile

# hues (sa/tabu/pt) — last "(SA|Tabu|PT) finished: ... obj=... time=...s tts=...s"
HUES_FINISH_RE = re.compile(
    r"(SA|Tabu|PT)\s+finished:.*?status=([^,]+).*?obj=(-?[\d.eE+]+).*?time=([\d.]+)s"
    r"(?:,\s*tts=([\d.]+)s)?"
)

# abs3 (qbpp runner) — final "Incumbent: -39.424115" line in === Result === block,
# also matches "Wall time:" / "TTS:" lines that follow.
ABS3_INCUMBENT_RE = re.compile(r"^Incumbent:\s*(-?[\d.eE+]+)\s*$", re.MULTILINE)
ABS3_WALL_RE = re.compile(r"^Wall time:\s*([\d.]+)s\s*$", re.MULTILINE)
ABS3_TTS_RE = re.compile(r"^TTS:\s*([\d.]+)s\s*$", re.MULTILINE)


def parse_hues_log(text: str) -> tuple[float | None, float | None, float | None, str]:
    """Return (obj, wall_time, tts, status). Picks last 'finished:' line."""
    last = None
    for m in HUES_FINISH_RE.finditer(text):
        last = m
    if last is None:
        return None, None, None, "unparsed"
    status = last.group(2).strip()
    obj = float(last.group(3))
    wall = float(last.group(4))
    tts = float(last.group(5)) if last.group(5) else None
    return obj, wall, tts, status


def parse_abs3_log(text: str) -> tuple[float | None, float | None, float | None, str]:
    inc_m = ABS3_INCUMBENT_RE.search(text)
    if inc_m is None:
        return None, None, None, "unparsed"
    obj = float(inc_m.group(1))
    wall_m = ABS3_WALL_RE.search(text)
    tts_m = ABS3_TTS_RE.search(text)
    wall = float(wall_m.group(1)) if wall_m else None
    tts = float(tts_m.group(1)) if tts_m else None
    return obj, wall, tts, "completed"


def wilson_lcb(k: int, n: int, z: float = Z_95) -> float:
    if n == 0:
        return 0.0
    if k == 0:
        return 0.0
    p = k / n
    denom = 1.0 + z * z / n
    centre = p + z * z / (2 * n)
    radius = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return max(0.0, (centre - radius) / denom)


def tts_99(p_lcb: float, t_run: float = TIME_LIMIT, p_target: float = P_TARGET) -> float:
    if p_lcb <= 0:
        return math.inf
    if p_lcb >= 1:
        return t_run  # degenerate; LCB clamps below 1 unless n is huge
    return t_run * math.log(1 - p_target) / math.log(1 - p_lcb)


EXCLUDED_REPO_SUFFIXES: tuple[str, ...] = ("random-spin-glass",)


def _is_excluded_repo(name: str) -> bool:
    return any(name.endswith(suf) for suf in EXCLUDED_REPO_SUFFIXES)


def iter_problem_repos() -> list[Path]:
    return sorted(
        p for p in ROOT.iterdir()
        if p.is_dir() and p.name[:2].isdigit() and "-" in p.name
        and (p / "results" / "heuristics_tts").is_dir()
        and not _is_excluded_repo(p.name)
    )


def load_bks() -> dict[tuple[str, str], float]:
    bks = {}
    with BKS_CSV.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            bks[(r["problem_repo"], r["instance"])] = float(r["e_target"])
    return bks


def main() -> None:
    bks = load_bks()

    # rows: (repo, method, instance) -> list of (obj, wall, tts, status)
    rows: dict[tuple[str, str, str], list[tuple[float | None, float | None, float | None, str]]] = {}

    for repo_dir in iter_problem_repos():
        repo = repo_dir.name
        tts_root = repo_dir / "results" / "heuristics_tts"
        for method_dir in sorted(tts_root.iterdir()):
            if not method_dir.is_dir():
                continue
            method = method_dir.name
            log_dir = method_dir / "logs"
            if not log_dir.is_dir():
                continue
            for log_path in sorted(log_dir.glob("*.log")):
                stem = log_path.stem  # <instance>_seedNN
                if "_seed" not in stem:
                    continue
                instance = stem.rsplit("_seed", 1)[0]
                text = log_path.read_text(encoding="utf-8", errors="replace")
                if method == "abs3":
                    parsed = parse_abs3_log(text)
                else:
                    parsed = parse_hues_log(text)
                rows.setdefault((repo, method, instance), []).append(parsed)

    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "problem_repo", "instance", "method", "n_seeds", "n_success",
            "p_hit", "p_hit_lcb", "tts_99_s",
            "e_target", "e_best_found", "mean_wall_s", "median_tts_single_s",
        ])
        for (repo, method, instance), runs in sorted(rows.items()):
            e_tgt = bks.get((repo, instance))
            if e_tgt is None:
                continue
            n = len(runs)
            successes = 0
            wall_times = []
            single_tts = []
            e_best = math.inf
            for obj, wall, tts, status in runs:
                if obj is not None and obj < e_best:
                    e_best = obj
                if obj is not None and obj <= e_tgt + EPSILON:
                    successes += 1
                    if tts is not None:
                        single_tts.append(tts)
                if wall is not None:
                    wall_times.append(wall)
            p_hit = successes / n if n else 0.0
            p_lcb = wilson_lcb(successes, n)
            tts99 = tts_99(p_lcb)
            mean_wall = sum(wall_times) / len(wall_times) if wall_times else float("nan")
            median_tts = (sorted(single_tts)[len(single_tts) // 2]
                          if single_tts else float("nan"))
            w.writerow([
                repo, instance, method, n, successes,
                f"{p_hit:.6f}", f"{p_lcb:.6f}",
                ("inf" if math.isinf(tts99) else f"{tts99:.6f}"),
                f"{e_tgt:.12g}", ("nan" if math.isinf(e_best) else f"{e_best:.12g}"),
                f"{mean_wall:.6f}", f"{median_tts:.6f}",
            ])

    print(f"wrote {OUT_CSV} with {len(rows)} (instance, method) groups")


if __name__ == "__main__":
    main()
