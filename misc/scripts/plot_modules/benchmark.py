from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .common import BENCHMARK_CSV, OUT_DIR, ensure_out_dir, family_palette


def plot_benchmark_performance(save: bool = True) -> plt.Figure:
    """3-panel benchmark results from benchmark_results.csv.

    Exports to PDF by default.
    """

    df = pd.read_csv(BENCHMARK_CSV)
    df["time_s_num"] = df["time_s"].astype(str).str.extract(r"([\d.]+)").astype(float)
    df["gap"] = df.apply(
        lambda r: abs(r["best_bound"] - r["objective"]) / max(abs(r["objective"]), 1e-10)
        if r["status"] == "TimeLimit" else 0.0,
        axis=1,
    )

    families = df["problem_repo"].unique().tolist()
    pal = family_palette(families)
    status_colors = {"Optimal": "#2ca02c", "TimeLimit": "#d62728"}

    fig, axes = plt.subplots(1, 3, figsize=(16, 5))
    fig.suptitle("HUBOLib — BnB Benchmark Results", fontsize=14, fontweight="bold")

    # ---- (a) n_vars vs time ----
    ax = axes[0]
    for status, grp in df.groupby("status"):
        ax.scatter(
            grp["n_vars"], grp["time_s_num"],
            c=status_colors.get(status, "grey"),
            s=50,
            alpha=0.7,
            edgecolors="white",
            linewidths=0.4,
            label=status,
        )
    ax.set_xlabel(r"Number of variables ($n$)")
    ax.set_ylabel(r"Solve time ($\mathrm{s}$)")
    ax.set_title("(a) Solve time vs problem size")
    ax.legend(title="Status", fontsize=9)

    # ---- (b) % optimal per family ----
    ax = axes[1]
    stats = df.groupby("problem_repo")["status"].apply(lambda s: (s == "Optimal").mean() * 100).reset_index()
    stats.columns = ["problem_repo", "pct_optimal"]
    stats = stats.sort_values("pct_optimal", ascending=True)
    colors = [pal[f] for f in stats["problem_repo"]]
    bars = ax.barh(
        [f.split("-", 1)[-1] for f in stats["problem_repo"]],
        stats["pct_optimal"],
        color=colors,
        edgecolor="white",
        height=0.6,
    )
    ax.set_xlim(0, 105)
    ax.set_xlabel(r"\% instances solved to optimality")
    ax.set_title("(b) Optimality rate by family")
    for bar, val in zip(bars, stats["pct_optimal"]):
        ax.text(
            bar.get_width() + 1,
            bar.get_y() + bar.get_height() / 2,
            f"{val:.0f}\\%",
            va="center",
            fontsize=8,
        )

    # ---- (c) gap vs density (only TimeLimit) ----
    ax = axes[2]
    tl = df[df["status"] == "TimeLimit"]
    if not tl.empty:
        for fam, grp in tl.groupby("problem_repo"):
            ax.scatter(
                grp["density"], grp["gap"],
                c=[pal[fam]] * len(grp),
                s=60 + 20 * grp["max_degree"],
                alpha=0.75,
                edgecolors="white",
                linewidths=0.4,
                label=fam,
            )
        ax.set_xlabel("Density")
        ax.set_ylabel(r"Optimality gap at time limit")
        ax.set_title("(c) Gap vs density (time-limited)")
        ax.legend(fontsize=8, title="Family")
    else:
        ax.text(0.5, 0.5, "No time-limited runs", ha="center", va="center", transform=ax.transAxes, fontsize=12, color="grey")
        ax.set_title("(c) Gap vs density (time-limited)")

    plt.tight_layout()
    if save:
        ensure_out_dir()
        fig.savefig(OUT_DIR / "02_benchmark_performance.pdf")
        print(f"Saved → {OUT_DIR}/02_benchmark_performance.pdf")

    return fig
