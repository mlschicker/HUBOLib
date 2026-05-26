#!/usr/bin/env python3
"""Summarize the kernelization-scan CSV into tables and plots.

Reads ``misc/metrics/kernelization_scan.csv`` (produced by
``misc/scripts/run_kernelization_scan.sh``) and writes:

  misc/tables/kernelization_*.md           - per-family / per-rule tables
  misc/plots/kernelization_*.{png,pdf}     - visual summaries

Run with:
    /scratch/opt/mschicker/miniconda3/envs/qbench/bin/python \\
        misc/scripts/plot_kernelization_scan.py
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.lines
import matplotlib.patches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CSV = ROOT / "misc" / "metrics" / "kernelization_scan.csv"
TABLES_DIR = ROOT / "misc" / "tables"
PLOTS_DIR = ROOT / "misc" / "plots" / "kernelization"

# Cumulative config order (also drives plot/table ordering).
CONFIG_ORDER = ["00_none", "01_dominance", "02_+roof_duality", "03_+coupling", "04_+sflip"]
CONFIG_SHORT = {
    "00_none": "none",
    "01_dominance": "+dom",
    "02_+roof_duality": "+RD",
    "03_+coupling": "+coup",
    "04_+sflip": "+sflip",
}

# Discrete colors per family, kept stable across plots.
FAMILY_COLORS = {
    "01-p-spin":                "#1f77b4",
    "02-labs-golay":            "#ff7f0e",
    "03-max-xor-sat":           "#2ca02c",
    "04-mixed-spin-cauchy":     "#d62728",
    "05-sourlas-codes":         "#9467bd",
    "06-costas-arrays":         "#8c564b",
    "07-densest-subhypergraph": "#e377c2",
    "08-cover-problems":        "#7f7f7f",
    "09-random-hubo":           "#bcbd22",
    "10-random-spin-glass":     "#17becf",
}

# ---------------------------------------------------------------------------
# Load and tag
# ---------------------------------------------------------------------------

def load_scan(csv_path: Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    # Family lives in the path: .../HUBOLib/<family>/models/...
    fam_re = re.compile(r"/(\d\d-[^/]+)/models/")
    df["family"] = df["instance"].apply(lambda p: (fam_re.search(p) or [None, "unknown"])[1])
    df["instance_short"] = df["instance"].apply(lambda p: os.path.basename(p))
    df["var_pct_fixed"] = np.where(
        df["n_vars_init"] > 0,
        100.0 * df["vars_fixed"] / df["n_vars_init"],
        0.0,
    )
    df["term_pct_elim"] = np.where(
        df["n_terms_init"] > 0,
        100.0 * df["terms_eliminated"] / df["n_terms_init"],
        0.0,
    )
    # Configs sorted by canonical order.
    df["config"] = pd.Categorical(df["config"], categories=CONFIG_ORDER, ordered=True)
    return df.sort_values(["family", "instance_short", "config"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------

def fmt_md_table(df: pd.DataFrame, floatfmt: str = "{:.1f}") -> str:
    headers = list(df.columns)
    rows = [headers, ["---"] * len(headers)]
    for _, r in df.iterrows():
        rows.append([
            floatfmt.format(v) if isinstance(v, (float, np.floating)) else str(v)
            for v in r.values
        ])
    widths = [max(len(row[c]) for row in rows) for c in range(len(headers))]
    out = []
    for ri, row in enumerate(rows):
        cells = [row[c].rjust(widths[c]) for c in range(len(headers))]
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def table_per_family_summary(df: pd.DataFrame) -> str:
    """Per-family × per-config: mean % var reduction & mean rounds."""
    out = []
    out.append("# Kernelization scan — per-family summary\n")
    out.append("Mean variable reduction (%) per family, by cumulative kernelization config.\n")
    pivot_var = (
        df.groupby(["family", "config"], observed=True)["var_pct_fixed"]
        .mean()
        .unstack("config")
        .reindex(columns=CONFIG_ORDER)
    )
    pivot_var.columns = [CONFIG_SHORT[c] for c in pivot_var.columns]
    pivot_var = pivot_var.reset_index().rename(columns={"family": "family"})
    out.append(fmt_md_table(pivot_var, "{:.1f}"))
    out.append("")

    out.append("## Mean term reduction (%)\n")
    pivot_term = (
        df.groupby(["family", "config"], observed=True)["term_pct_elim"]
        .mean()
        .unstack("config")
        .reindex(columns=CONFIG_ORDER)
    )
    pivot_term.columns = [CONFIG_SHORT[c] for c in pivot_term.columns]
    out.append(fmt_md_table(pivot_term.reset_index(), "{:.1f}"))
    out.append("")

    out.append("## Mean kernelization rounds\n")
    pivot_rounds = (
        df.groupby(["family", "config"], observed=True)["rounds"]
        .mean()
        .unstack("config")
        .reindex(columns=CONFIG_ORDER)
    )
    pivot_rounds.columns = [CONFIG_SHORT[c] for c in pivot_rounds.columns]
    out.append(fmt_md_table(pivot_rounds.reset_index(), "{:.2f}"))
    out.append("")

    out.append("## Mean wall-clock per kernelization call (ms)\n")
    pivot_ms = (
        df.groupby(["family", "config"], observed=True)["elapsed_ms"]
        .mean()
        .unstack("config")
        .reindex(columns=CONFIG_ORDER)
    )
    pivot_ms.columns = [CONFIG_SHORT[c] for c in pivot_ms.columns]
    out.append(fmt_md_table(pivot_ms.reset_index(), "{:.3f}"))
    return "\n".join(out)


def table_per_rule_contribution(df: pd.DataFrame) -> str:
    """At the final cumulative config (04_+sflip), break down which rule fired."""
    final = df[df["config"] == "04_+sflip"].copy()
    grouped = final.groupby("family", observed=True).agg(
        n_instances=("instance", "count"),
        vars_init=("n_vars_init", "sum"),
        vars_fixed=("vars_fixed", "sum"),
        by_dominance=("dominance_fixed", "sum"),
        by_roof_duality=("roof_duality_fixed", "sum"),
        by_coupling=("coupling_fixed", "sum"),
        by_sflip=("sflip_fixed", "sum"),
    )
    grouped["var_pct_fixed"] = 100.0 * grouped["vars_fixed"] / grouped["vars_init"]
    grouped = grouped.reset_index()[
        [
            "family", "n_instances", "vars_init", "vars_fixed", "var_pct_fixed",
            "by_dominance", "by_roof_duality", "by_coupling", "by_sflip",
        ]
    ]
    grouped["var_pct_fixed"] = grouped["var_pct_fixed"].round(1)
    out = ["# Kernelization rule contribution (cumulative, all rules on)\n"]
    out.append("Total variables fixed per rule across the family. Each variable is counted under the rule that *first* fixed it (because cumulative passes only ever observe fresh fixes from newly-enabled rules).\n")
    out.append(fmt_md_table(grouped))
    return "\n".join(out)


def table_perm_symmetries(df: pd.DataFrame) -> str:
    """One row per family: how often nauty found nontrivial permutation gens."""
    perm = df[df["config"] == "00_none"].copy()
    perm = perm[perm["n_perm_generators"] >= 0]
    if perm.empty:
        return "# Permutation symmetries — no data (detection disabled)\n"

    grouped = perm.groupby("family", observed=True).agg(
        n_scanned=("instance", "count"),
        n_with_symmetry=("n_perm_generators", lambda s: int((s > 0).sum())),
        max_generators=("n_perm_generators", "max"),
        median_generators=("n_perm_generators", "median"),
        total_generators=("n_perm_generators", "sum"),
        mean_detect_ms=("perm_detect_ms", "mean"),
    ).reset_index()
    grouped["share_with_symmetry"] = (100.0 * grouped["n_with_symmetry"] / grouped["n_scanned"]).round(0)

    grouped = grouped[
        [
            "family", "n_scanned", "n_with_symmetry", "share_with_symmetry",
            "max_generators", "median_generators", "total_generators", "mean_detect_ms",
        ]
    ]
    out = [
        "# Permutation symmetry generators per family\n",
        "Detected by nauty on the colored incidence graph. Costas n>=7 was excluded ",
        "(nauty too slow). Each generator yields one symmetry-breaking cut downstream.\n",
        fmt_md_table(grouped, "{:.1f}"),
    ]
    out.append("")
    # And the top individual instances:
    top = perm.sort_values("n_perm_generators", ascending=False).head(15)
    top = top[["family", "instance_short", "n_vars_init", "n_terms_init", "n_perm_generators", "perm_detect_ms"]]
    out.append("## Top instances by generator count\n")
    out.append(fmt_md_table(top, "{:.2f}"))
    return "\n".join(out)


# ---------------------------------------------------------------------------
# LaTeX tables
# ---------------------------------------------------------------------------

# Pretty family names used in LaTeX captions / row labels.
FAMILY_PRETTY = {
    "01-p-spin":                r"$p$-spin spin glass",
    "02-labs":                  "LABS",
    "02-golay":                 "Golay",
    "02-labs-golay":            "LABS / Golay",
    "03-max-xor-sat":           "MAX-XOR-$k$-SAT",
    "04-mixed-spin-cauchy":     "mixed-degree Cauchy",
    "05-sourlas-codes":         "Sourlas code",
    "06-costas-arrays":         "Costas array",
    "07-densest-subhypergraph": "densest sub-hypergraph",
    "08-cover-problems":        "hitting set",
    "09-random-hubo":           "random degree-$k$ HUBO",
    "10-random-spin-glass":     "random spin glass",
}


def _split_labs_golay(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with the 02-labs-golay family split into
    02-labs / 02-golay based on the instance filename prefix.

    Used by the LaTeX emitters only — the markdown / plot outputs keep the
    combined family for consistency with the existing artefacts.
    """
    out = df.copy()
    mask = out["family"] == "02-labs-golay"
    base = out.loc[mask, "instance"].apply(os.path.basename)
    out.loc[mask, "family"] = np.where(
        base.str.startswith("golay_"), "02-golay", "02-labs"
    )
    return out


def _fmt_pct(x: float) -> str:
    """Format a percentage value with one decimal; collapse exact 0."""
    if x == 0.0 or (isinstance(x, float) and np.isnan(x)):
        return "0.0"
    return f"{x:.1f}"


def latex_kernelization_per_family(df: pd.DataFrame) -> str:
    """Min / mean / max % variable reduction per family, per cumulative config,
    with a trailing block of min / mean / max permutation-symmetry generators.

    The 'none' config column is dropped since it is identically zero by
    definition (no rules enabled).
    """
    configs = [c for c in CONFIG_ORDER if c != "00_none"]
    short = [CONFIG_SHORT[c] for c in configs]
    n_cfg = len(configs)

    df = _split_labs_golay(df)
    grouped = (
        df[df["config"].isin(configs)]
        .groupby(["family", "config"], observed=True)["var_pct_fixed"]
        .agg(["min", "mean", "max"])
        .reset_index()
    )
    perm = df[(df["config"] == "00_none") & (df["n_perm_generators"] >= 0)]
    perm_stats = perm.groupby("family", observed=True)["n_perm_generators"].agg(
        ["min", "mean", "max"]
    )

    n_blocks = n_cfg + 1  # +1 for the symmetry-generators block

    lines: list[str] = []
    lines.append(r"% Auto-generated by misc/scripts/plot_kernelization_scan.py — do not edit by hand.")
    lines.append(r"\begin{table}[!ht]")
    lines.append(r"  \centering")
    lines.append(r"  \small")
    lines.append(
        r"  \caption{Per-family kernelization variable reduction (\%) under "
        r"cumulative rule configurations, alongside the number of "
        r"permutation-symmetry generators detected by nauty on the colored "
        r"incidence graph (one symmetry-breaking cut per generator; Costas "
        r"$n \geq 7$ excluded as nauty is too slow). Kernelization rules are "
        r"added in the order shown (\texttt{+dom}: binary/spin dominance; "
        r"\texttt{+RD}: roof duality / QPBO; \texttt{+coup}: spin coupling "
        r"reduction; \texttt{+sflip}: $S$-flip symmetry breaking). For the "
        r"\texttt{+rule} columns, statistics are min / mean / max of "
        r"$100 \cdot \mathrm{vars\_fixed} / \mathrm{vars\_init}$ over the "
        r"instances in each family; the \texttt{none} configuration is "
        r"omitted because it fixes no variables by construction. For the "
        r"\texttt{gens} column, statistics are min / mean / max number of "
        r"generators per instance.}")
    lines.append(r"  \label{tab:kernelization-per-family}")
    lines.append(r"  \begin{adjustbox}{width=1.0\textwidth,center=\textwidth}")
    col_spec = "l" + "rrr" * n_blocks
    lines.append(r"  \begin{tabular}{" + col_spec + r"}")
    lines.append(r"    \toprule")
    header_top = ["", *[r"\multicolumn{3}{c}{\texttt{" + s + "}}" for s in short]]
    header_top.append(r"\multicolumn{3}{c}{\texttt{gens}}")
    lines.append("    " + " & ".join(header_top) + r" \\")
    cmid = " ".join(
        rf"\cmidrule(lr){{{2 + 3 * i}-{4 + 3 * i}}}" for i in range(n_blocks)
    )
    lines.append("    " + cmid)
    sub_header = ["Family"] + ["min", "mean", "max"] * n_blocks
    lines.append("    " + " & ".join(sub_header) + r" \\")
    lines.append(r"    \midrule")

    pivot = grouped.set_index(["family", "config"])
    for fam in sorted(df["family"].unique()):
        row = [FAMILY_PRETTY.get(fam, fam)]
        for cfg in configs:
            try:
                stats = pivot.loc[(fam, cfg)]
                row.append(_fmt_pct(stats["min"]))
                row.append(_fmt_pct(stats["mean"]))
                row.append(_fmt_pct(stats["max"]))
            except KeyError:
                row.extend(["0.0", "0.0", "0.0"])
        if fam in perm_stats.index:
            s = perm_stats.loc[fam]
            row.append(f"{int(s['min'])}")
            row.append(f"{s['mean']:.1f}")
            row.append(f"{int(s['max'])}")
        else:
            row.extend(["--", "--", "--"])
        lines.append("    " + " & ".join(row) + r" \\")

    lines.append(r"    \bottomrule")
    lines.append(r"  \end{tabular}")
    lines.append(r"  \end{adjustbox}")
    lines.append(r"\end{table}")
    return "\n".join(lines) + "\n"


def latex_perm_symmetries(df: pd.DataFrame) -> str:
    """Min / mean / max number of permutation-symmetry generators per family."""
    df = _split_labs_golay(df)
    perm = df[(df["config"] == "00_none") & (df["n_perm_generators"] >= 0)].copy()
    grouped = perm.groupby("family", observed=True)["n_perm_generators"].agg(
        ["count", "min", "mean", "max"]
    ).reset_index()

    lines: list[str] = []
    lines.append(r"% Auto-generated by misc/scripts/plot_kernelization_scan.py — do not edit by hand.")
    lines.append(r"\begin{table}[!ht]")
    lines.append(r"  \centering")
    lines.append(r"  \small")
    lines.append(
        r"  \caption{Permutation-symmetry generators detected by nauty on "
        r"the colored incidence graph, one symmetry-breaking cut per "
        r"generator. Statistics are min / mean / max number of generators "
        r"over the $n_{\mathrm{scan}}$ instances of each family. Costas "
        r"arrays with $n \geq 7$ were excluded (nauty too slow).}")
    lines.append(r"  \label{tab:perm-symmetries}")
    lines.append(r"  \begin{tabular}{lrrrr}")
    lines.append(r"    \toprule")
    lines.append(r"    Family & $n_{\mathrm{scan}}$ & min & mean & max \\")
    lines.append(r"    \midrule")

    for _, r in grouped.iterrows():
        fam_pretty = FAMILY_PRETTY.get(r["family"], r["family"])
        lines.append(
            f"    {fam_pretty} & {int(r['count'])} & {int(r['min'])} & "
            f"{r['mean']:.1f} & {int(r['max'])} " + r"\\"
        )

    lines.append(r"    \bottomrule")
    lines.append(r"  \end{tabular}")
    lines.append(r"\end{table}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Plots
# ---------------------------------------------------------------------------

def _boxplot_with_strip(
    ax,
    groups: list,
    positions: np.ndarray,
    box_color: str,
    width: float = 0.6,
    jitter: float = 0.08,
    point_size: float = 12.0,
) -> None:
    """Draw a boxplot with overlaid jittered strip plot for individual instances.

    Box = IQR, line = median, diamond = mean, whiskers = 1.5*IQR, points = outliers
    plus every observation jittered horizontally so the full distribution is visible
    even when many values are equal (a common case in this dataset).
    """
    bp = ax.boxplot(
        groups,
        positions=positions,
        widths=width,
        showmeans=True,
        meanprops=dict(marker="D", markerfacecolor="white",
                       markeredgecolor="black", markersize=5),
        medianprops=dict(color="black", linewidth=1.3),
        boxprops=dict(facecolor=box_color, edgecolor="black", alpha=0.55, linewidth=0.8),
        whiskerprops=dict(color="black", linewidth=0.8),
        capprops=dict(color="black", linewidth=0.8),
        flierprops=dict(marker="o", markerfacecolor="black",
                        markeredgecolor="black", markersize=3.5, alpha=0.6),
        patch_artist=True,
    )
    # Overlay all individual observations so degenerate distributions stay visible.
    rng = np.random.default_rng(0)
    for vals, pos in zip(groups, positions):
        if len(vals) == 0:
            continue
        jx = pos + rng.uniform(-jitter, jitter, size=len(vals))
        ax.scatter(jx, vals, s=point_size, alpha=0.45, color=box_color,
                   edgecolor="black", linewidth=0.3, zorder=3)
    return bp


def _filter_and_order_families(
    df: pd.DataFrame, value_col: str, threshold: float = 0.0
) -> tuple[list[str], list[str]]:
    """Split families into 'active' (max value strictly above threshold) and
    'inactive' (everything else), and order the active ones by max value
    descending so the most-affected families are leftmost in the plot.
    """
    max_by_fam = df.groupby("family", observed=True)[value_col].max()
    active = max_by_fam[max_by_fam > threshold].sort_values(ascending=False).index.tolist()
    inactive = [f for f in sorted(df["family"].unique()) if f not in active]
    return active, inactive


def _annotate_inactive(ax, inactive: list[str], label: str, x: float = 0.02, y: float = 0.97) -> None:
    if not inactive:
        return
    text = f"{label}:\n" + "\n".join(f"  • {f}" for f in inactive)
    ax.text(
        x, y, text, transform=ax.transAxes, fontsize=8,
        va="top", ha="left", color="#444444",
        bbox=dict(boxstyle="round,pad=0.4", facecolor="white",
                  edgecolor="#cccccc", alpha=0.85),
    )


def plot_per_family_var_reduction(df: pd.DataFrame, out_path: Path) -> None:
    """Small multiples: one panel per family with reductions, each showing
    boxplots of % variable reduction across the cumulative configs. Each
    panel has its own y-axis range so families with vastly different reduction
    scales (random-hubo at 100% vs sourlas-codes at 2%) remain readable.

    Families where *no* rule ever fixed a variable are dropped and listed in
    the figure's annotation.
    """
    active, inactive = _filter_and_order_families(df, "var_pct_fixed", threshold=0.0)
    configs = CONFIG_ORDER
    n_cfg = len(configs)

    cmap = matplotlib.colormaps.get_cmap("viridis").resampled(n_cfg)
    cfg_colors = [cmap(i) for i in range(n_cfg)]

    n = len(active)
    ncols = min(4, n)
    nrows = (n + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(4.2 * ncols, 3.6 * nrows),
                             squeeze=False)
    axes_flat = axes.flatten()

    for ai, fam in enumerate(active):
        ax = axes_flat[ai]
        groups = [df[(df["family"] == fam) & (df["config"] == c)]["var_pct_fixed"].values
                  for c in configs]
        positions = np.arange(n_cfg)
        for ci, (vals, pos) in enumerate(zip(groups, positions)):
            _boxplot_with_strip(ax, [vals], np.array([pos]),
                                cfg_colors[ci], width=0.55, jitter=0.10,
                                point_size=14.0)
        ax.set_xticks(positions)
        ax.set_xticklabels([CONFIG_SHORT[c] for c in configs], fontsize=8)
        ax.set_title(fam, fontsize=10)
        ax.grid(axis="y", alpha=0.25)
        ax.set_axisbelow(True)
        # Auto y-range with a little headroom; clamp to >= a couple of percent.
        all_vals = np.concatenate([v for v in groups if len(v)])
        if len(all_vals):
            y_top = max(np.max(all_vals) * 1.15, 2.0)
        else:
            y_top = 2.0
        ax.set_ylim(bottom=-y_top * 0.05, top=y_top)
        ax.set_ylabel("var fixed (%)", fontsize=9)

    # Hide any unused subplot axes.
    for ax in axes_flat[len(active):]:
        ax.set_axis_off()

    # Shared legend at the top of the figure.
    cfg_handles = [
        matplotlib.patches.Patch(facecolor=cfg_colors[i], edgecolor="black",
                                 alpha=0.55, label=CONFIG_SHORT[configs[i]])
        for i in range(n_cfg)
    ]
    stat_handles = [
        matplotlib.lines.Line2D([0], [0], color="black", linewidth=1.3, label="median"),
        matplotlib.lines.Line2D([0], [0], marker="D", color="black",
                                markerfacecolor="white", linestyle="",
                                markersize=5, label="mean"),
        matplotlib.lines.Line2D([0], [0], marker="o", color="black", linestyle="",
                                markersize=4, alpha=0.6, label="instance"),
    ]
    fig.suptitle("Kernelization variable reduction per family — per-panel y-scale\n"
                 "(families ordered by max reduction; zero-reduction families omitted)",
                 fontsize=11)
    fig.legend(handles=cfg_handles + stat_handles, loc="lower center",
               ncols=len(cfg_handles) + len(stat_handles), fontsize=8,
               frameon=False, bbox_to_anchor=(0.5, -0.01))

    if inactive:
        fig.text(0.01, 0.01,
                 "no rule fired: " + ", ".join(inactive),
                 fontsize=8, color="#555555")

    fig.tight_layout(rect=[0, 0.04, 1, 0.96])
    fig.savefig(out_path.with_suffix(".png"), dpi=160, bbox_inches="tight")
    fig.savefig(out_path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)


def plot_per_rule_contribution(df: pd.DataFrame, out_path: Path) -> None:
    """Per-rule, per-family boxplot of the % of variables that each rule fixed
    on each instance (all rules enabled, cumulative). The strip plot overlays
    every individual instance so distribution shape and outliers are visible.
    """
    final = df[df["config"] == "04_+sflip"].copy()
    rules = ["dominance", "roof_duality", "coupling", "sflip"]
    rule_cols = {
        "dominance":    "dominance_fixed",
        "roof_duality": "roof_duality_fixed",
        "coupling":     "coupling_fixed",
        "sflip":        "sflip_fixed",
    }
    rule_colors = {
        "dominance":    "#4c72b0",
        "roof_duality": "#dd8452",
        "coupling":     "#55a868",
        "sflip":        "#c44e52",
    }
    for rule in rules:
        final[f"{rule}_pct"] = np.where(
            final["n_vars_init"] > 0,
            100.0 * final[rule_cols[rule]] / final["n_vars_init"],
            0.0,
        )
    # "max contribution by any rule" → use that as the activity score.
    final["any_pct"] = final[[f"{r}_pct" for r in rules]].max(axis=1)
    active, inactive = _filter_and_order_families(final, "any_pct", threshold=0.0)

    # Drop rules that never fired on any active family.
    fa = final[final["family"].isin(active)]
    fired_rules = [r for r in rules if (fa[f"{r}_pct"] > 0).any()]
    if not fired_rules:
        fired_rules = rules
    n_rules = len(fired_rules)

    n = len(active)
    ncols = min(4, n)
    nrows = (n + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(4.2 * ncols, 3.6 * nrows),
                             squeeze=False)
    axes_flat = axes.flatten()

    for ai, fam in enumerate(active):
        ax = axes_flat[ai]
        groups = [fa[fa["family"] == fam][f"{r}_pct"].values for r in fired_rules]
        positions = np.arange(n_rules)
        for ri, (vals, pos) in enumerate(zip(groups, positions)):
            _boxplot_with_strip(ax, [vals], np.array([pos]),
                                rule_colors[fired_rules[ri]],
                                width=0.55, jitter=0.10, point_size=14.0)
        ax.set_xticks(positions)
        ax.set_xticklabels(fired_rules, fontsize=8, rotation=15, ha="right")
        ax.set_title(fam, fontsize=10)
        ax.grid(axis="y", alpha=0.25)
        ax.set_axisbelow(True)
        all_vals = np.concatenate([v for v in groups if len(v)])
        if len(all_vals):
            y_top = max(np.max(all_vals) * 1.15, 2.0)
        else:
            y_top = 2.0
        ax.set_ylim(bottom=-y_top * 0.05, top=y_top)
        ax.set_ylabel("var fixed (%)", fontsize=9)

    for ax in axes_flat[len(active):]:
        ax.set_axis_off()

    rule_handles = [
        matplotlib.patches.Patch(facecolor=rule_colors[r], edgecolor="black",
                                 alpha=0.55, label=r) for r in fired_rules
    ]
    stat_handles = [
        matplotlib.lines.Line2D([0], [0], color="black", linewidth=1.3, label="median"),
        matplotlib.lines.Line2D([0], [0], marker="D", color="black",
                                markerfacecolor="white", linestyle="",
                                markersize=5, label="mean"),
        matplotlib.lines.Line2D([0], [0], marker="o", color="black", linestyle="",
                                markersize=4, alpha=0.6, label="instance"),
    ]
    fig.suptitle("Per-rule contribution to variable fixing — per-panel y-scale\n"
                 "(families ordered by max contribution; zero-reduction families omitted)",
                 fontsize=11)
    fig.legend(handles=rule_handles + stat_handles, loc="lower center",
               ncols=len(rule_handles) + len(stat_handles), fontsize=8,
               frameon=False, bbox_to_anchor=(0.5, -0.01))

    note_parts = []
    if inactive:
        note_parts.append("no rule fired: " + ", ".join(inactive))
    skipped_rules = [r for r in rules if r not in fired_rules]
    if skipped_rules:
        note_parts.append("rule never fired: " + ", ".join(skipped_rules))
    if note_parts:
        fig.text(0.01, 0.01, " | ".join(note_parts), fontsize=8, color="#555555")

    fig.tight_layout(rect=[0, 0.04, 1, 0.96])
    fig.savefig(out_path.with_suffix(".png"), dpi=160, bbox_inches="tight")
    fig.savefig(out_path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)


def plot_perm_generators(df: pd.DataFrame, out_path: Path) -> None:
    """Per-family boxplot of the number of permutation-symmetry generators
    detected by nauty (one symmetry-breaking cut per generator). Families
    with zero generators on every instance are omitted from the axis and
    listed in a side note.
    """
    perm = df[(df["config"] == "00_none") & (df["n_perm_generators"] >= 0)].copy()
    active, inactive = _filter_and_order_families(perm, "n_perm_generators", threshold=0.0)

    if not active:
        fig, ax = plt.subplots(figsize=(8, 3))
        ax.text(0.5, 0.5, "no permutation generators detected", ha="center",
                va="center", transform=ax.transAxes, fontsize=12, color="#666666")
        ax.set_axis_off()
        fig.savefig(out_path.with_suffix(".png"), dpi=160)
        fig.savefig(out_path.with_suffix(".pdf"))
        plt.close(fig)
        return

    groups = [perm[perm["family"] == f]["n_perm_generators"].values for f in active]
    counts = [len(g) for g in groups]
    means = [float(np.mean(g)) if len(g) else 0.0 for g in groups]
    maxes = [int(np.max(g)) if len(g) else 0 for g in groups]
    positions = np.arange(len(active))

    fig, ax = plt.subplots(figsize=(10, 6))
    for fam, vals, pos in zip(active, groups, positions):
        _boxplot_with_strip(
            ax, [vals], np.array([pos]),
            FAMILY_COLORS.get(fam, "gray"),
            width=0.55, jitter=0.10, point_size=30.0,
        )
    for pos, mx, n in zip(positions, maxes, counts):
        ax.text(pos, mx + 0.4, f"max={mx}\nn={n}",
                ha="center", va="bottom", fontsize=9, color="#333333")

    ax.set_xticks(positions)
    ax.set_xticklabels(active, rotation=20, ha="right")
    ax.set_ylabel("# permutation generators (= # symmetry-breaking cuts)")
    ax.set_title("Permutation symmetry generators per family\n"
                 "(families ordered by max generator count; zero-symmetry families omitted)")
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)
    ax.set_ylim(top=(max(maxes) if maxes else 1) * 1.3 + 1)

    stat_handles = [
        matplotlib.lines.Line2D([0], [0], color="black", linewidth=1.3, label="median"),
        matplotlib.lines.Line2D([0], [0], marker="D", color="black",
                                markerfacecolor="white", linestyle="",
                                markersize=5, label="mean"),
        matplotlib.lines.Line2D([0], [0], marker="o", color="black", linestyle="",
                                markersize=4, alpha=0.6, label="instance"),
    ]
    ax.legend(handles=stat_handles, loc="upper right", fontsize=9)
    _annotate_inactive(ax, inactive, "no symmetry detected:")

    fig.tight_layout()
    fig.savefig(out_path.with_suffix(".png"), dpi=160)
    fig.savefig(out_path.with_suffix(".pdf"))
    plt.close(fig)


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", type=Path, default=DEFAULT_CSV,
                    help="kernelization-scan CSV")
    ap.add_argument("--tables-dir", type=Path, default=TABLES_DIR)
    ap.add_argument("--plots-dir", type=Path, default=PLOTS_DIR)
    args = ap.parse_args()

    if not args.csv.exists():
        print(f"missing CSV: {args.csv}", file=sys.stderr)
        return 1

    args.tables_dir.mkdir(parents=True, exist_ok=True)
    args.plots_dir.mkdir(parents=True, exist_ok=True)

    df = load_scan(args.csv)
    print(f"loaded {len(df)} rows across {df['family'].nunique()} families and "
          f"{df['instance'].nunique()} instances")

    # Tables ---------------------------------------------------------------
    (args.tables_dir / "kernelization_per_family.md").write_text(
        table_per_family_summary(df), encoding="utf-8")
    (args.tables_dir / "kernelization_per_rule.md").write_text(
        table_per_rule_contribution(df), encoding="utf-8")
    (args.tables_dir / "kernelization_perm_symmetries.md").write_text(
        table_perm_symmetries(df), encoding="utf-8")
    (args.tables_dir / "kernelization_per_family.tex").write_text(
        latex_kernelization_per_family(df), encoding="utf-8")
    (args.tables_dir / "kernelization_perm_symmetries.tex").write_text(
        latex_perm_symmetries(df), encoding="utf-8")
    print(f"wrote tables to {args.tables_dir}")

    # Plots ----------------------------------------------------------------
    plot_per_family_var_reduction(df, args.plots_dir / "kernelization_var_reduction")
    plot_per_rule_contribution(df, args.plots_dir / "kernelization_rule_contribution")
    plot_perm_generators(df, args.plots_dir / "kernelization_perm_symmetries")
    print(f"wrote plots to {args.plots_dir}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
