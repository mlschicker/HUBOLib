from __future__ import annotations

import pandas as pd
import seaborn as sns

from .common import METRICS_CSV, OUT_DIR, ensure_out_dir, family_palette


def plot_instance_pairplot(save: bool = True):
    """Seaborn pairplot of selected instance metrics.

    Exports to PDF by default.
    """

    df = pd.read_csv(METRICS_CSV)
    families = df["problem_repo"].unique().tolist()
    pal = family_palette(families)
    cols = ["n_vars", "n_terms", "max_degree", "density", "coeff_mean_abs"]
    cols = [c for c in cols if c in df.columns]

    g = sns.pairplot(
        df[cols + ["problem_repo"]],
        hue="problem_repo",
        palette=pal,
        plot_kws={"alpha": 0.65, "s": 30, "edgecolor": "none"},
        diag_kind="hist",
        corner=True,
    )
    g.figure.suptitle("Instance metric pairplot by family", y=1.01, fontsize=13, fontweight="bold")

    if save:
        ensure_out_dir()
        g.figure.savefig(OUT_DIR / "06_instance_pairplot.pdf")
        print(f"Saved → {OUT_DIR}/06_instance_pairplot.pdf")

    return g.figure
