"""
HUBOLib Comprehensive Plotting Suite
=====================================
Install dependencies:
    pip install pandas numpy matplotlib seaborn umap-learn scikit-learn gurobi-logtools

Generate all plots:
    python misc/scripts/plot_instances.py

Generate specific plots:
    python misc/scripts/plot_instances.py --plots overview benchmark umap gurobi
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Ensure the repository root is on sys.path so imports like
# `misc.scripts.plot_modules...` work when running this as a script.
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import matplotlib.pyplot as plt

from misc.scripts.plot_modules.benchmark import plot_benchmark_performance
from misc.scripts.plot_modules.common import GUROBI_LOG, OUT_DIR, ensure_out_dir
from misc.scripts.plot_modules.gurobi_comparison import plot_gurobi_comparison
from misc.scripts.plot_modules.metrics_heatmap import plot_metrics_heatmap
from misc.scripts.plot_modules.overview import plot_instance_overview
from misc.scripts.plot_modules.pairplot import plot_instance_pairplot
from misc.scripts.plot_modules.umap_landscape import (
    plot_umap_landscape,
    plot_umap_per_class,
)


ALL_PLOTS = {
    "overview": plot_instance_overview,
    "benchmark": plot_benchmark_performance,
    "umap": plot_umap_landscape,
    "gurobi": plot_gurobi_comparison,
    "heatmap": plot_metrics_heatmap,
    "pairplot": plot_instance_pairplot,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate HUBOLib figures (all exported as PDF by default).",
    )
    parser.add_argument(
        "--plots",
        nargs="*",
        default=list(ALL_PLOTS.keys()),
        choices=sorted(ALL_PLOTS.keys()),
        help=f"Which plots to generate (default: all: {', '.join(sorted(ALL_PLOTS))})",
    )
    parser.add_argument(
        "--instance",
        default=None,
        help="Path to a single .hubo instance for the UMAP plot. "
             "If omitted, one UMAP is produced per NN-* class (smallest instance each).",
    )
    parser.add_argument(
        "--gurobi-log",
        default=None,
        help=f"Path to Gurobi log file (default: {GUROBI_LOG})",
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="Show plots interactively instead of saving PDFs",
    )
    args = parser.parse_args(argv)

    save = not args.no_save
    if save:
        ensure_out_dir()
        print(f"Output directory: {OUT_DIR}")

    for name in args.plots:
        print(f"\n--- Generating: {name} ---")
        if name == "umap":
            if args.instance is None:
                plot_umap_per_class(save=save)
            else:
                plot_umap_landscape(instance_path=args.instance, save=save)
        elif name == "gurobi":
            plot_gurobi_comparison(log_path=args.gurobi_log, save=save)
        else:
            ALL_PLOTS[name](save=save)

    if not save:
        plt.show()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
