from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from .common import METRICS_CSV, OUT_DIR, ensure_out_dir


def plot_metrics_heatmap(save: bool = True) -> plt.Figure:
    """Pearson correlation heatmap of numeric instance metrics.

    Exports to PDF by default.
    """

    df = pd.read_csv(METRICS_CSV)
    numeric_cols = [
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
    ]
    numeric_cols = [c for c in numeric_cols if c in df.columns]
    corr = df[numeric_cols].corr()

    fig, ax = plt.subplots(figsize=(10, 8))
    mask = np.triu(np.ones_like(corr, dtype=bool))
    sns.heatmap(
        corr,
        mask=mask,
        annot=True,
        fmt=".2f",
        cmap="coolwarm",
        center=0,
        vmin=-1,
        vmax=1,
        linewidths=0.5,
        ax=ax,
        annot_kws={"size": 8},
    )
    ax.set_title("Instance metric correlations (Pearson)", fontsize=13, fontweight="bold")
    plt.tight_layout()

    if save:
        ensure_out_dir()
        fig.savefig(OUT_DIR / "05_metrics_heatmap.pdf")
        print(f"Saved → {OUT_DIR}/05_metrics_heatmap.pdf")

    return fig
