#!/usr/bin/env python3

from __future__ import annotations

import csv
from pathlib import Path
import sys
from typing import Iterable

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR / "misc"))

from benchlib.hubo_metrics import parse_hubo_metrics


EXCLUDED_REPO_SUFFIXES: tuple[str, ...] = ("random-spin-glass",)


def _is_excluded_repo(name: str) -> bool:
    return any(name.endswith(suf) for suf in EXCLUDED_REPO_SUFFIXES)


def problem_repos(hubo_root: Path) -> list[Path]:
    repos = [
        p
        for p in hubo_root.iterdir()
        if p.is_dir() and p.name[:2].isdigit() and "-" in p.name and (p / "instances").exists()
        and not _is_excluded_repo(p.name)
    ]
    print(f"found {repos} problem repos")
    return sorted(repos)


def iter_instance_files(hubo_root: Path) -> Iterable[tuple[str, Path, Path]]:
    """Iterate over all HUBO files in flattened per-repo structure."""
    for repo in problem_repos(hubo_root):
        repo_name = repo.name
        repo_instances = repo / "models" / "hubo" / "instances"
        # Directly in repo/instances/ (no native_spin/native_bin subdirs)
        for path in sorted(repo_instances.glob("*.hubo")):
            yield repo_name, repo_instances, path

        repo_instances = repo / "models" / "spin" / "instances"
        # Directly in repo/instances/ (no native_spin/native_bin subdirs)
        for path in sorted(repo_instances.glob("*.hubo")):
            yield repo_name, repo_instances, path


def main() -> None:
    hubo_root = ROOT_DIR
    out_dir = ROOT_DIR / "misc" / "metrics"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_csv = out_dir / "instance_metrics.csv"

    files = list(iter_instance_files(hubo_root))

    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "instance",
                "problem_repo",
                "var_type",
                "n_vars",
                "n_terms",
                "max_degree",
                "avg_degree",
                "density",
                "n_linear",
                "n_quadratic",
                "n_higher",
                "coeff_min",
                "coeff_max",
                "coeff_mean_abs",
                "path",
            ]
        )

        for repo_name, repo_instances, path in files:
            rel = path.relative_to(hubo_root)
            metrics = parse_hubo_metrics(path)
            writer.writerow(
                [
                    metrics.instance,
                    repo_name,
                    metrics.var_type,
                    metrics.n_vars,
                    metrics.n_terms,
                    metrics.max_degree,
                    f"{metrics.avg_degree:.6f}",
                    f"{metrics.density:.12f}",
                    metrics.n_linear,
                    metrics.n_quadratic,
                    metrics.n_higher,
                    f"{metrics.coeff_min:.12g}",
                    f"{metrics.coeff_max:.12g}",
                    f"{metrics.coeff_mean_abs:.12g}",
                    str(rel),
                ]
            )

    print(f"wrote {out_csv} ({len(files)} instances)")


if __name__ == "__main__":
    main()
