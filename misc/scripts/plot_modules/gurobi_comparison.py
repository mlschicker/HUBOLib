from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from .common import BENCHMARK_CSV, GUROBI_LOG, OUT_DIR, ensure_out_dir


def plot_gurobi_comparison(log_path: str | Path | None = None, save: bool = True) -> plt.Figure:
    """Parse a Gurobi log file and produce convergence comparisons.

    Exports to PDF by default.
    """

    try:
        import gurobi_logtools as glt  # noqa: PLC0415
    except ImportError:
        print("gurobi-logtools not installed — skipping Gurobi plot.  pip install gurobi-logtools")
        return None  # type: ignore[return-value]

    log_path = Path(log_path) if log_path else GUROBI_LOG
    if not log_path.exists():
        print(f"Gurobi log not found: {log_path}")
        return None  # type: ignore[return-value]

    print(f"Parsing Gurobi log: {log_path}")
    results = glt.get_dataframe([str(log_path)])
    timeline = glt.get_progress([str(log_path)])

    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    fig.suptitle(f"Gurobi MIP Solver — {log_path.name}", fontsize=13, fontweight="bold")

    run_colors = sns.color_palette("tab10", n_colors=max(len(timeline), 1))

    # ---- (a) Incumbent trajectory ----
    ax = axes[0]
    for idx, (run_id, run_df) in enumerate(timeline.items()):
        if "Time" not in run_df.columns or "Incumbent" not in run_df.columns:
            continue
        inc = run_df.dropna(subset=["Incumbent"])
        if inc.empty:
            continue
        label = str(run_id)[:30]
        ax.step(inc["Time"], inc["Incumbent"], where="post", color=run_colors[idx], lw=1.5, label=label)
    ax.set_xlabel(r"Wall time ($\mathrm{s}$)")
    ax.set_ylabel(r"Incumbent objective")
    ax.set_title("(a) Incumbent trajectory")
    ax.legend(fontsize=7, loc="upper right")

    # ---- (b) MIP gap ----
    ax = axes[1]
    for idx, (run_id, run_df) in enumerate(timeline.items()):
        if "Time" not in run_df.columns or "Gap" not in run_df.columns:
            continue
        gap = run_df.dropna(subset=["Gap"])
        if gap.empty:
            continue
        ax.step(
            gap["Time"],
            gap["Gap"].clip(upper=200),
            where="post",
            color=run_colors[idx],
            lw=1.5,
            label=str(run_id)[:30],
        )
    ax.set_xlabel(r"Wall time ($\mathrm{s}$)")
    ax.set_ylabel(r"MIP gap (\%)")
    ax.set_title("(b) MIP gap over time")
    ax.legend(fontsize=7, loc="upper right")

    # ---- (c) Summary comparison with bnb ----
    ax = axes[2]
    bnb_df = pd.DataFrame()
    if BENCHMARK_CSV.exists():
        bnb_df = pd.read_csv(BENCHMARK_CSV)
        bnb_df["time_s_num"] = bnb_df["time_s"].astype(str).str.extract(r"([\d.]+)").astype(float)

    if not bnb_df.empty:
        status_colors = {"Optimal": "#2ca02c", "TimeLimit": "#d62728"}
        for status, grp in bnb_df.groupby("status"):
            ax.scatter(
                grp["n_vars"],
                grp["time_s_num"],
                c=status_colors.get(status, "grey"),
                s=40,
                alpha=0.7,
                marker="o",
                label=rf"BnB ({status})",
            )

    if not results.empty and "Runtime" in results.columns:
        mean_rt = float(results["Runtime"].mean())
        ax.axhline(mean_rt, color="steelblue", lw=2, linestyle="--", label=rf"Gurobi mean runtime ({mean_rt:.2f}s)")

    ax.set_xlabel(r"$n$ (BnB) / — (Gurobi mean)")
    ax.set_ylabel(r"Solve time ($\mathrm{s}$)")
    ax.set_title("(c) Gurobi vs BnB solve time")
    ax.legend(fontsize=8)

    plt.tight_layout()
    if save:
        ensure_out_dir()
        fig.savefig(OUT_DIR / "04_gurobi_comparison.pdf")
        print(f"Saved → {OUT_DIR}/04_gurobi_comparison.pdf")

    return fig
