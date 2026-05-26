#!/usr/bin/env python3
"""Aggregate per-solver run logs into CSVs, comparison plots, and LaTeX tables.

Walks every ``<repo>/results/<solver>/logs/*.log`` it finds for each known
solver (QBPP, HUES, SCIP, SCIP-spin, Gurobi, Gurobi-spin), writes one CSV per
solver under ``misc/metrics/``, and emits:

- runtime + final-gap scatter plots under ``misc/plots/runtime/``
- cactus plots under ``misc/plots/cactus/``
- bound-evolution plots under ``misc/plots/bounds/``
- LaTeX per-family tables under ``misc/tables/``

Usage::

    python misc/scripts/solver_results_summary.py                      # all repos
    python misc/scripts/solver_results_summary.py 01-p-spin            # one repo
    python misc/scripts/solver_results_summary.py --no-plot            # CSV only
    python misc/scripts/solver_results_summary.py --no-bounds          # skip bound plots

The implementation lives in ``plot_modules/solver_*.py`` — this file is just
the CLI driver. ``qbpp_log_summary.py`` is kept as a deprecated alias.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Make plot_modules importable as ``plot_modules.<x>``.
_THIS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_THIS_DIR))

from plot_modules.solver_logs import (  # noqa: E402
    collect_gurobi,
    collect_gurobi_spin,
    collect_hues,
    collect_hues_sg,
    collect_qbpp,
    collect_scip,
    collect_scip_spin,
    collect_xpress,
    collect_xpress_spin,
    discover_repos,
)
from plot_modules.solver_runtime_plots import (  # noqa: E402
    plot_best_bound_scatter,
    plot_gap_scatter,
    plot_runtime_scatter,
    plot_runtime_scatter_by_family,
    plot_runtime_scatter_pair_by_family,
)
from plot_modules.solver_cactus_plots import (  # noqa: E402
    plot_cactus_overall,
    plot_cactus_per_family,
)
from plot_modules.solver_bounds_plots import plot_bounds_evolution  # noqa: E402
from plot_modules.solver_tables import write_latex_tables_per_family  # noqa: E402
from plot_modules.solver_shared import solver_display  # noqa: E402


ROOT_DIR = Path(__file__).resolve().parent.parent.parent
QBPP_LOG_LIMIT_DEFAULT = 1800.0  # seconds — matches run_qbpp.sh TIME_LIMIT


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("repos", nargs="*",
                        help="Restrict to these problem repos (default: all).")
    parser.add_argument("--out", type=Path,
                        default=ROOT_DIR / "misc" / "metrics",
                        help="Per-solver CSV output directory.")
    parser.add_argument("--plots-dir", type=Path,
                        default=ROOT_DIR / "misc" / "plots",
                        help="Root output directory for plot subdirectories.")
    parser.add_argument("--tables-dir", type=Path,
                        default=ROOT_DIR / "misc" / "tables")
    parser.add_argument("--no-plot", action="store_true",
                        help="Skip all plots.")
    parser.add_argument("--no-tables", action="store_true",
                        help="Skip writing LaTeX tables.")
    parser.add_argument("--no-bounds", action="store_true",
                        help="Skip per-instance bound-evolution plots.")
    parser.add_argument("--time-limit", type=float,
                        default=QBPP_LOG_LIMIT_DEFAULT,
                        help="Solver time limit in seconds (used for capping "
                             "unfinished runs).")
    args = parser.parse_args()

    repos = discover_repos(ROOT_DIR)
    if args.repos:
        wanted = set(args.repos)
        repos = [r for r in repos if r.name in wanted]
    if not repos:
        print("No matching problem repos with any solver results directory.")
        sys.exit(1)
    print(f"Scanning {len(repos)} repo(s): {[r.name for r in repos]}")

    args.out.mkdir(parents=True, exist_ok=True)

    # ---- CSV collection ----------------------------------------------------
    qbpp_df = collect_qbpp(repos)
    qbpp_csv = args.out / "qbpp_results.csv"
    qbpp_df.to_csv(qbpp_csv, index=False)
    print(f"wrote {qbpp_csv}  [{len(qbpp_df)} qbpp runs]")

    hues_df = collect_hues(repos)
    hues_csv = args.out / "hues_results.csv"
    hues_df.to_csv(hues_csv, index=False)
    print(f"wrote {hues_csv}  [{len(hues_df)} hues runs]")

    hues_sg_df = collect_hues_sg(repos)
    if not hues_sg_df.empty:
        hues_sg_csv = args.out / "hues_sg_results.csv"
        hues_sg_df.to_csv(hues_sg_csv, index=False)
        print(f"wrote {hues_sg_csv}  [{len(hues_sg_df)} hues-sg runs]")

    scip_df = collect_scip(repos)
    scip_csv = args.out / "scip_results.csv"
    scip_df.to_csv(scip_csv, index=False)
    print(f"wrote {scip_csv}  [{len(scip_df)} scip runs]")

    scip_spin_df = collect_scip_spin(repos)
    if not scip_spin_df.empty:
        scip_spin_csv = args.out / "scip_spin_results.csv"
        scip_spin_df.to_csv(scip_spin_csv, index=False)
        print(f"wrote {scip_spin_csv}  [{len(scip_spin_df)} scip-spin runs]")

    gurobi_df = collect_gurobi(repos, time_limit_fallback=args.time_limit)
    if not gurobi_df.empty:
        gurobi_csv = args.out / "gurobi_results.csv"
        gurobi_df.to_csv(gurobi_csv, index=False)
        print(f"wrote {gurobi_csv}  [{len(gurobi_df)} gurobi runs]")

    gurobi_spin_df = collect_gurobi_spin(repos, time_limit_fallback=args.time_limit)
    if not gurobi_spin_df.empty:
        gurobi_spin_csv = args.out / "gurobi_spin_results.csv"
        gurobi_spin_df.to_csv(gurobi_spin_csv, index=False)
        print(f"wrote {gurobi_spin_csv}  [{len(gurobi_spin_df)} gurobi-spin runs]")

    xpress_df = collect_xpress(repos)
    if not xpress_df.empty:
        xpress_csv = args.out / "xpress_results.csv"
        xpress_df.to_csv(xpress_csv, index=False)
        print(f"wrote {xpress_csv}  [{len(xpress_df)} xpress runs]")

    xpress_spin_df = collect_xpress_spin(repos)
    if not xpress_spin_df.empty:
        xpress_spin_csv = args.out / "xpress_spin_results.csv"
        xpress_spin_df.to_csv(xpress_spin_csv, index=False)
        print(f"wrote {xpress_spin_csv}  [{len(xpress_spin_df)} xpress-spin runs]")

    all_solver_frames = {
        "QBPP":        qbpp_df,
        "HUES":        hues_df,
        "HUES-SG":     hues_sg_df,
        "SCIP":        scip_df,
        "SCIP-spin":   scip_spin_df,
        "Gurobi":      gurobi_df,
        "Gurobi-spin": gurobi_spin_df,
        "Xpress":      xpress_df,
        "Xpress-spin": xpress_spin_df,
    }

    metrics_csv = args.out / "instance_metrics.csv"

    # Plot output subdirectories. Each plot module writes into its own
    # subdirectory so the top-level plots/ stays browsable.
    runtime_dir = args.plots_dir / "runtime"
    cactus_dir = args.plots_dir / "cactus"
    bounds_dir = args.plots_dir / "bounds"

    if not args.no_plot:
        # ---- HUES vs other-solver runtime + final-gap scatter --------------
        if not hues_df.empty:
            for solver_name in ("QBPP", "SCIP", "Gurobi"):
                solver_df = all_solver_frames[solver_name]
                if solver_df.empty:
                    continue
                plot_runtime_scatter_by_family(
                    solver_df, hues_df,
                    left_name=solver_display(solver_name), right_name="HUES",
                    out_path=runtime_dir / f"{solver_name.lower()}_vs_hues_runtime.pdf",
                    time_limit=args.time_limit,
                    instance_metrics_csv=metrics_csv,
                )
            for solver_name in ("SCIP", "Gurobi"):
                solver_df = all_solver_frames[solver_name]
                if solver_df.empty:
                    continue
                plot_gap_scatter(
                    solver_df, hues_df,
                    left_name=solver_display(solver_name), right_name="HUES",
                    out_path=runtime_dir / f"{solver_name.lower()}_vs_hues_gap.pdf",
                    time_limit=args.time_limit,
                    instance_metrics_csv=metrics_csv,
                )

        # ---- HUES-SG (subgradient bound) vs HUES head-to-head --------------
        if not hues_df.empty and not hues_sg_df.empty:
            plot_runtime_scatter_by_family(
                hues_sg_df, hues_df,
                left_name="HUES-SG", right_name="HUES",
                out_path=runtime_dir / "hues_sg_vs_hues_runtime.pdf",
                time_limit=args.time_limit,
                instance_metrics_csv=metrics_csv,
            )
            plot_best_bound_scatter(
                hues_sg_df, hues_df,
                left_name="HUES-SG", right_name="HUES",
                out_path=runtime_dir / "hues_sg_vs_hues_bound.pdf",
                instance_metrics_csv=metrics_csv,
            )

        # ---- spin vs binary head-to-heads ----------------------------------
        # Gurobi-spin vs Gurobi keeps both plot variants (n_vars-colored + by-family).
        if not gurobi_df.empty and not gurobi_spin_df.empty:
            plot_runtime_scatter(
                gurobi_spin_df, gurobi_df,
                left_name="Gurobi-spin", right_name="Gurobi",
                out_path=runtime_dir / "gurobi_spin_vs_gurobi_runtime.pdf",
                time_limit=args.time_limit,
                instance_metrics_csv=metrics_csv,
            )
            plot_runtime_scatter_by_family(
                gurobi_spin_df, gurobi_df,
                left_name="Gurobi-spin", right_name="Gurobi",
                out_path=runtime_dir / "gurobi_spin_vs_gurobi_runtime_byfamily.pdf",
                time_limit=args.time_limit,
                instance_metrics_csv=metrics_csv,
            )

        # SCIP-spin vs SCIP — mirrors the Gurobi-spin/Gurobi comparison.
        if not scip_df.empty and not scip_spin_df.empty:
            plot_runtime_scatter(
                scip_spin_df, scip_df,
                left_name="SCIP-spin", right_name="SCIP",
                out_path=runtime_dir / "scip_spin_vs_scip_runtime.pdf",
                time_limit=args.time_limit,
                instance_metrics_csv=metrics_csv,
            )
            plot_runtime_scatter_by_family(
                scip_spin_df, scip_df,
                left_name="SCIP-spin", right_name="SCIP",
                out_path=runtime_dir / "scip_spin_vs_scip_runtime_byfamily.pdf",
                time_limit=args.time_limit,
                instance_metrics_csv=metrics_csv,
            )

        # Combined spin-vs-binary scatter: both SCIP and Gurobi side by side
        # with a shared family legend, so the two solvers' spin-formulation
        # behavior can be compared at a glance.
        spin_pairs: list[tuple] = []
        if not scip_df.empty and not scip_spin_df.empty:
            spin_pairs.append((scip_spin_df, scip_df, "SCIP-spin", "SCIP"))
        if not gurobi_df.empty and not gurobi_spin_df.empty:
            spin_pairs.append((gurobi_spin_df, gurobi_df, "Gurobi-spin", "Gurobi"))
        if spin_pairs:
            plot_runtime_scatter_pair_by_family(
                spin_pairs,
                out_path=runtime_dir / "spin_vs_binary_runtime_byfamily.pdf",
                time_limit=args.time_limit,
                instance_metrics_csv=metrics_csv,
            )

        # ---- Cactus plots --------------------------------------------------
        # Xpress / Xpress-spin are collected (CSVs above) but intentionally
        # excluded from cactus plots; the per-CSV summaries remain available
        # for ad-hoc inspection.
        cactus_frames = {
            name: df for name, df in all_solver_frames.items()
            if name not in ("Xpress", "Xpress-spin")
        }
        plot_cactus_per_family(
            solver_frames=cactus_frames,
            out_dir=cactus_dir,
            time_limit=args.time_limit,
            instance_metrics_csv=metrics_csv,
        )
        plot_cactus_per_family(
            solver_frames=cactus_frames,
            out_dir=cactus_dir,
            time_limit=args.time_limit,
            instance_metrics_csv=metrics_csv,
            time_col="tts_s",
            time_label="Time to best solution (s)",
            name_suffix="_tts",
        )
        plot_cactus_overall(
            solver_frames=cactus_frames,
            out_dir=cactus_dir,
            time_limit=args.time_limit,
            instance_metrics_csv=metrics_csv,
        )
        plot_cactus_overall(
            solver_frames=cactus_frames,
            out_dir=cactus_dir,
            time_limit=args.time_limit,
            instance_metrics_csv=metrics_csv,
            out_name="cactus_overall_tts",
            time_col="tts_s",
            time_label="Time to best solution (s)",
        )

        # Families with a spin formulation: spin vs binary cactus.
        spin_families: set[str] = set()
        if not gurobi_spin_df.empty:
            spin_families |= set(gurobi_spin_df["problem_repo"].dropna().unique())
        if not scip_spin_df.empty:
            spin_families |= set(scip_spin_df["problem_repo"].dropna().unique())
        if spin_families:
            spin_frames = {
                name: (df[df["problem_repo"].isin(spin_families)].copy()
                       if not df.empty else df)
                for name, df in cactus_frames.items()
            }
            plot_cactus_overall(
                solver_frames=spin_frames,
                out_dir=cactus_dir,
                time_limit=args.time_limit,
                instance_metrics_csv=metrics_csv,
                out_name="cactus_overall_spin",
                subset_label="spin instances",
            )
            plot_cactus_overall(
                solver_frames=spin_frames,
                out_dir=cactus_dir,
                time_limit=args.time_limit,
                instance_metrics_csv=metrics_csv,
                out_name="cactus_overall_spin_tts",
                subset_label="spin instances",
                time_col="tts_s",
                time_label="Time to best solution (s)",
            )

            binary_frames = {
                name: (df[~df["problem_repo"].isin(spin_families)].copy()
                       if not df.empty else df)
                for name, df in cactus_frames.items()
                if name not in ("Gurobi-spin", "SCIP-spin")
            }
            plot_cactus_overall(
                solver_frames=binary_frames,
                out_dir=cactus_dir,
                time_limit=args.time_limit,
                instance_metrics_csv=metrics_csv,
                out_name="cactus_overall_binary",
                subset_label="binary instances",
            )
            plot_cactus_overall(
                solver_frames=binary_frames,
                out_dir=cactus_dir,
                time_limit=args.time_limit,
                instance_metrics_csv=metrics_csv,
                out_name="cactus_overall_binary_tts",
                subset_label="binary instances",
                time_col="tts_s",
                time_label="Time to best solution (s)",
            )

    if not args.no_tables:
        write_latex_tables_per_family(
            solver_frames=all_solver_frames,
            out_dir=args.tables_dir,
            time_limit=args.time_limit,
        )

    if not args.no_bounds:
        plot_bounds_evolution(
            repos=repos,
            out_dir=bounds_dir,
            time_limit=args.time_limit,
        )


if __name__ == "__main__":
    main()
