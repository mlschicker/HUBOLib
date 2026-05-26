from __future__ import annotations

import math

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd

from .common import METRICS_CSV, OUT_DIR, ensure_out_dir, family_palette, safe_log_clip


def _degree_marker(degree: int):
    d = int(degree)
    if d <= 2:
        return "o"
    return (d, 0, 0)


def _marker_style_for_degree(degree: int) -> tuple[str, float]:
    return ("white", 0.4)


def _legend_handles(df: pd.DataFrame, pal: dict[str, tuple], fam_order: list[str]):
    fam_patches = [mpatches.Patch(color=pal[f], label=f) for f in fam_order]
    deg_handles = [
        plt.Line2D(
            [0], [0],
            marker=_degree_marker(int(d)),
            color="grey",
            markerfacecolor="grey",
            markeredgecolor=_marker_style_for_degree(int(d))[0],
            linestyle="None",
            markersize=8,
            markeredgewidth=_marker_style_for_degree(int(d))[1],
            label=rf"$d={int(d)}$",
        )
        for d in sorted(df["max_degree"].dropna().unique())
    ]
    return fam_patches, deg_handles


def _save(fig: plt.Figure, name: str) -> None:
    ensure_out_dir()
    out = OUT_DIR / name
    fig.savefig(out, bbox_inches="tight")
    print(f"Saved → {out}")


def _plot_size_vs_density(df, pal, fam_order, save: bool) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(7, 5), constrained_layout=True)
    for fam, grp in df.groupby("problem_repo"):
        for deg, sub in grp.groupby("max_degree"):
            marker = _degree_marker(int(deg))
            size = 32 + 7 * max(int(deg) - 2, 0)
            edgecolor, lw = _marker_style_for_degree(int(deg))
            ax.scatter(
                sub["n_vars"], sub["density"],
                c=[pal[fam]] * len(sub),
                s=size,
                marker=marker,
                alpha=0.75,
                edgecolors=edgecolor,
                linewidths=lw,
            )
    ax.set_xlim(10, 60 * 1.1)
    ax.set_yscale("log")
    ax.set_xlabel(r"Number of variables ($n$)")
    ax.set_ylabel("Density (log scale)")

    fam_patches, deg_handles = _legend_handles(df, pal, fam_order)
    fig.legend(
        handles=fam_patches + deg_handles,
        loc="outside lower center",
        ncol=5,
        fontsize=8,
        frameon=True,
    )

    if save:
        _save(fig, "01a_instance_overview_size_density.pdf")
    return fig


def _pretty_family(fam: str) -> str:
    if len(fam) >= 3 and fam[:2].isdigit() and fam[2] == "-":
        return fam[3:]
    return fam


def _plot_size_vs_terms(df, pal, fam_order, save: bool) -> plt.Figure:
    DEG_MARKERS = {2: "o", 3: "^", 4: "D", 5: "p", 6: "h", 7: "8", 8: "X"}
    DEG_SIZE = {2: 48, 3: 56, 4: 46, 5: 62, 6: 64, 7: 64, 8: 60}

    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    fig.subplots_adjust(left=0.075, right=0.72, top=0.95, bottom=0.135)

    n_min_data = int(df["n_vars"].min())
    n_max_data = int(df["n_vars"].max())
    x_left = max(2, n_min_data - 1)
    x_right = int(n_max_data * 1.15)
    ax.set_xlim(x_left, x_right)
    ax.set_xscale("log")

    degs = sorted({int(d) for d in df["max_degree"].dropna().unique() if int(d) >= 1})

    y_data = pd.to_numeric(df.get("n_terms", pd.Series(dtype=float)), errors="coerce").dropna()
    if not y_data.empty:
        y_low = max(1.0, float(y_data.min()) * 0.6)
        y_high = float(y_data.max()) * 1.6
    else:
        y_low, y_high = 1.0, 1e4
    ax.set_ylim(y_low, y_high)
    ax.set_yscale("log")

    for fam in fam_order:
        grp = df[df["problem_repo"] == fam]
        for deg, sub in grp.groupby("max_degree"):
            d_int = int(deg)
            ax.scatter(
                sub["n_vars"], sub["n_terms"],
                color=pal[fam],
                s=DEG_SIZE.get(d_int, 50),
                marker=DEG_MARKERS.get(d_int, "o"),
                alpha=0.9,
                edgecolors="white",
                linewidths=0.6,
                zorder=3,
            )

    ax.set_xlabel(r"Number of variables $n$", fontsize=11)
    ax.set_ylabel(r"Number of terms $m$", fontsize=11)

    import matplotlib.ticker as mticker
    x_major = [10, 20, 30, 50, 100, 200, 500]
    x_major = [t for t in x_major if x_left <= t <= x_right]
    ax.xaxis.set_major_locator(mticker.FixedLocator(x_major))
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _p: f"{int(v)}"))
    ax.xaxis.set_minor_locator(mticker.LogLocator(base=10, subs=[2, 3, 4, 5, 6, 7, 8, 9]))
    ax.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax.tick_params(axis="both", which="major", labelsize=9.5, length=4)
    ax.tick_params(axis="both", which="minor", length=2)

    ax.grid(True, which="major", alpha=0.35, lw=0.55)
    ax.grid(True, which="minor", alpha=0.18, lw=0.4)
    ax.set_axisbelow(True)

    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_linewidth(0.7)
        ax.spines[s].set_color("0.35")

    # Per-family variable type and instance count for the legend.
    fam_var_type = df.groupby("problem_repo")["var_type"].agg(
        lambda s: s.iloc[0] if not s.empty else "?"
    ).to_dict()
    fam_count = df.groupby("problem_repo").size().to_dict()
    spin_fams = [f for f in fam_order if fam_var_type.get(f) == "SPIN"]
    bin_fams = [f for f in fam_order if fam_var_type.get(f) == "BIN"]

    def _fam_handle(f):
        return plt.Line2D(
            [0], [0],
            marker="o", linestyle="None",
            markerfacecolor=pal[f], markeredgecolor="white",
            markeredgewidth=0.6, markersize=8,
            label=f"{_pretty_family(f)}  ({fam_count.get(f, 0)})",
        )

    deg_handles = [
        plt.Line2D(
            [0], [0],
            marker=DEG_MARKERS.get(int(d), "o"), linestyle="None",
            markerfacecolor="0.42", markeredgecolor="white",
            markeredgewidth=0.6,
            markersize=math.sqrt(DEG_SIZE.get(int(d), 50)),
            label=rf"$d = {int(d)}$",
        )
        for d in degs
    ]

    def _style_legend(lg, title_weight: str = "semibold"):
        lg.get_frame().set_linewidth(0.6)
        lg.get_title().set_fontweight(title_weight)
        lg.get_title().set_ha("left")

    legend_kw = dict(
        title_fontsize=9, fontsize=8.3,
        frameon=True, framealpha=0.97,
        edgecolor="0.82",
        ncol=1,
        labelspacing=0.35, handletextpad=0.5, borderpad=0.55,
        alignment="left",
        bbox_transform=fig.transFigure,
    )

    # Three legends stacked on the right of the plot. First placed at
    # a tentative x, then re-anchored so the widest legend is flush
    # with the right edge (no trailing whitespace) and the stack is
    # vertically centered against the axes.
    legend_gap = 0.02
    legend_right = 0.985

    sections = []
    if spin_fams:
        sections.append(([_fam_handle(f) for f in spin_fams],
                         r"Spin variables  $\{-1,+1\}$"))
    if bin_fams:
        sections.append(([_fam_handle(f) for f in bin_fams],
                         r"Binary variables  $\{0,1\}$"))
    sections.append((deg_handles, "Max degree"))

    placed = []
    y_cursor = 0.965
    for handles, title in sections:
        lg = fig.legend(
            handles=handles, title=title,
            loc="upper left",
            bbox_to_anchor=(0.73, y_cursor),
            **legend_kw,
        )
        _style_legend(lg)
        fig.canvas.draw()
        bb = lg.get_window_extent().transformed(fig.transFigure.inverted())
        placed.append((lg, bb))
        y_cursor = bb.y0 - legend_gap

    max_right = max(bb.x1 for _, bb in placed)
    x_shift = legend_right - max_right
    stack_top = placed[0][1].y1
    stack_bot = placed[-1][1].y0
    stack_h = stack_top - stack_bot
    axes_top = 0.95
    axes_bot = 0.135
    target_top = axes_top - ((axes_top - axes_bot) - stack_h) / 2
    y_shift = target_top - stack_top

    for lg, bb in placed:
        lg.set_bbox_to_anchor((bb.x0 + x_shift, bb.y1 + y_shift), transform=fig.transFigure)

    if save:
        ensure_out_dir()
        out = OUT_DIR / "01b_instance_overview_size_terms.pdf"
        # bbox_inches="tight" (set globally in common.py) shrinks
        # the page to the artist bounding box, which excludes
        # fig-coordinate legends positioned just inside the figure
        # right edge — explicitly use the full figure size.
        from matplotlib.transforms import Bbox
        w, h = fig.get_size_inches()
        fig.savefig(out, bbox_inches=Bbox.from_extents(0, 0, w, h))
        print(f"Saved → {out}")
    return fig


def _plot_degree_by_family(df, pal, fam_order, save: bool) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(7, 5), constrained_layout=True)
    parts = ax.violinplot(
        [df.loc[df["problem_repo"] == f, "max_degree"].values for f in fam_order],
        positions=range(len(fam_order)),
        showmedians=True,
        widths=0.6,
    )
    for pc, fam in zip(parts["bodies"], fam_order):
        pc.set_facecolor(pal[fam])
        pc.set_alpha(0.7)
    ax.set_xticks(range(len(fam_order)))
    ax.set_xticklabels([f.split("-", 1)[-1] for f in fam_order], rotation=30, ha="right")
    ax.set_ylabel(r"Max polynomial degree ($d$)")
    dmin = int(df["max_degree"].min())
    dmax = int(df["max_degree"].max())
    ax.set_ylim(dmin - 0.5, dmax + 0.5)
    ax.set_yticks(list(range(dmin, dmax + 1)))

    if save:
        _save(fig, "01c_instance_overview_degree.pdf")
    return fig


def _plot_coeff_spread(df, pal, fam_order, save: bool) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(7, 5), constrained_layout=True)
    spread = safe_log_clip((df["coeff_max"] - df["coeff_min"]).abs().to_numpy())
    spread_series = pd.Series(spread, index=df.index)
    parts = ax.violinplot(
        [spread_series[df["problem_repo"] == f].values for f in fam_order],
        positions=range(len(fam_order)),
        showmedians=True,
        widths=0.6,
    )
    for pc, fam in zip(parts["bodies"], fam_order):
        pc.set_facecolor(pal[fam])
        pc.set_alpha(0.7)
    ax.set_xticks(range(len(fam_order)))
    ax.set_xticklabels([f.split("-", 1)[-1] for f in fam_order], rotation=30, ha="right")
    ax.set_ylabel(r"Coeff range ($\max-\min$)")
    ax.set_yscale("log")

    if save:
        _save(fig, "01d_instance_overview_coeff_spread.pdf")
    return fig


def plot_instance_overview(save: bool = True) -> list[plt.Figure]:
    """Instance library overview, exported as four separate PDFs."""

    df = pd.read_csv(METRICS_CSV)
    # Cover-problems live at n=500 with very few terms; including them
    # compresses every other family into the left margin, so they are
    # excluded from the visual overview.
    df = df[df["problem_repo"] != "08-cover-problems"].copy()
    families = df["problem_repo"].unique().tolist()
    pal = family_palette(families)
    fam_order = sorted(df["problem_repo"].unique())

    figs = [
        _plot_size_vs_density(df, pal, fam_order, save),
        _plot_size_vs_terms(df, pal, fam_order, save),
        _plot_degree_by_family(df, pal, fam_order, save),
        _plot_coeff_spread(df, pal, fam_order, save),
    ]
    return figs
