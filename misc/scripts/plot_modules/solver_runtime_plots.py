"""Runtime + final-gap + best-bound scatter plots comparing two solvers.

- :func:`plot_runtime_scatter` — color encodes ``n_vars``, marker shape
  encodes ``max_degree``. One degree-symbol legend; no family colors.
- :func:`plot_runtime_scatter_by_family` — color encodes ``problem_repo``,
  marker shape still encodes ``max_degree``.
- :func:`plot_gap_scatter` — final-gap scatter colored by family.
- :func:`plot_best_bound_scatter` — final dual-bound scatter colored by family.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from plot_modules.solver_shared import (
    degree_marker,
    install_tex_style,
    load_instance_metrics,
    row_gap_pct,
)


def plot_runtime_scatter(
    left: pd.DataFrame,
    right: pd.DataFrame,
    *,
    left_name: str,
    right_name: str,
    out_path: Path,
    time_limit: float,
    instance_metrics_csv: Path,
) -> None:
    """Scatter ``left`` solver wall-time against ``right`` runtime, per instance.

    Color encodes the number of variables; marker shape encodes ``max_degree``
    (deg 3 → triangle, 4 → square, 5 → pentagon, …).
    """
    import matplotlib.pyplot as plt
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize
    from matplotlib.lines import Line2D

    install_tex_style()

    if left.empty or right.empty:
        print(f"No data for {left_name} or {right_name} — skipping scatter.")
        return

    lcols = ["instance", "problem_repo", "wall_time_s", "status"]
    if "n_vars" in left.columns:
        lcols.append("n_vars")
    ldf = left[lcols].copy().rename(columns={"wall_time_s": "left_wall_s", "status": "left_status"})
    ldf["left_wall_s"] = ldf["left_wall_s"].fillna(time_limit)

    rdf = right[["instance", "problem_repo", "wall_time_s", "status"]].copy()
    rdf = rdf.rename(columns={"wall_time_s": "right_wall_s", "status": "right_status"})
    rdf["right_wall_s"] = rdf["right_wall_s"].fillna(time_limit)

    merged = ldf.merge(rdf, on=["instance", "problem_repo"], how="inner")
    if merged.empty:
        print(f"No overlapping ({left_name}, {right_name}) instances — skipping plot.")
        return

    metrics = load_instance_metrics(instance_metrics_csv)
    merged = merged.merge(metrics, on=["instance", "problem_repo"], how="left")
    fallback = merged["n_vars"] if "n_vars" in merged.columns else 0
    merged["n_vars_plot"] = merged["n_vars_hubo"].fillna(fallback).astype(float)
    missing_deg = merged["max_degree"].isna().sum()
    if missing_deg:
        print(f"  {missing_deg}/{len(merged)} instances missing max_degree — drawing as circles.")

    fig, ax = plt.subplots(figsize=(7.2, 6.0))

    lo = max(1e-3, min(merged["left_wall_s"].min(), merged["right_wall_s"].min()) / 2)
    hi = max(merged["left_wall_s"].max(), merged["right_wall_s"].max()) * 2
    ax.plot([lo, hi], [lo, hi], color="grey", lw=1, ls="--", zorder=0, label=r"$y=x$")
    for k, style in ((5, ":"), (25, (0, (1, 1)))):
        ax.plot([lo, hi], [lo / k, hi / k], color="grey", lw=0.8, ls=style, alpha=0.7, zorder=0)
        ax.plot([lo, hi], [lo * k, hi * k], color="grey", lw=0.8, ls=style, alpha=0.7, zorder=0)
    ax.axvline(time_limit, color="#d62728", lw=1.2, ls="--", alpha=0.8, zorder=0)
    ax.axhline(
        time_limit, color="#d62728", lw=1.2, ls="--", alpha=0.8, zorder=0,
        label=rf"time limit ({time_limit:g}s)",
    )

    nvar_min = float(merged["n_vars_plot"].min())
    nvar_max = float(merged["n_vars_plot"].max())
    norm = Normalize(vmin=nvar_min, vmax=max(nvar_max, nvar_min + 1))
    cmap = plt.get_cmap("viridis")

    degrees_present = sorted({int(d) for d in merged["max_degree"].dropna().unique()})
    for deg in degrees_present:
        sub = merged[merged["max_degree"] == deg]
        for hit_limit, marker_face_kw in (
            (False, {}),
            (True, {"linewidth": 1.6, "edgecolor": "crimson"}),
        ):
            mask = (
                sub["left_status"].astype(str).str.upper().ne("OPTIMAL")
                | sub["right_status"].astype(str).str.upper().ne("OPTIMAL")
            )
            chunk = sub[mask if hit_limit else ~mask]
            if chunk.empty:
                continue
            ax.scatter(
                chunk["right_wall_s"], chunk["left_wall_s"],
                c=chunk["n_vars_plot"], cmap=cmap, norm=norm,
                s=90, marker=degree_marker(deg),
                edgecolor=marker_face_kw.get("edgecolor", "black"),
                linewidth=marker_face_kw.get("linewidth", 0.5),
                zorder=3,
            )

    no_deg = merged[merged["max_degree"].isna()]
    if not no_deg.empty:
        ax.scatter(
            no_deg["right_wall_s"], no_deg["left_wall_s"],
            c=no_deg["n_vars_plot"], cmap=cmap, norm=norm,
            s=70, marker="o", edgecolor="black", linewidth=0.5, zorder=3,
        )

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_xlabel(rf"{right_name} wall time (s)")
    ax.set_ylabel(rf"{left_name} wall time (s)")
    ax.grid(True, which="major", axis="both", alpha=0.3)
    ax.grid(False, which="minor")

    sm = ScalarMappable(norm=norm, cmap=cmap)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, pad=0.02, fraction=0.045)
    cbar.set_label(r"Number of variables $n$")

    legend_handles = [
        Line2D([0], [0], color="grey", lw=1, ls="--", label=r"$y=x$"),
        Line2D([0], [0], color="grey", lw=0.8, ls=":", label=r"$5\times$ speedup"),
        Line2D([0], [0], color="grey", lw=0.8, ls=(0, (1, 1)), label=r"$25\times$ speedup"),
        Line2D([0], [0], color="#d62728", lw=1.2, ls="--", label=rf"time limit ({time_limit:g}s)"),
    ]
    for deg in degrees_present:
        legend_handles.append(
            Line2D([0], [0], marker=degree_marker(deg), color="w",
                   markerfacecolor="lightgrey", markeredgecolor="black",
                   markersize=10, lw=0, label=f"degree {deg}")
        )
    legend_handles.append(
        Line2D([0], [0], marker="o", color="w", markerfacecolor="lightgrey",
               markeredgecolor="crimson", markeredgewidth=1.6, markersize=10,
               lw=0, label="hit time limit")
    )
    ax.legend(handles=legend_handles, fontsize=8, loc="lower right", framealpha=0.95)

    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    print(f"wrote {out_path}  [{len(merged)} instances]")


def plot_runtime_scatter_by_family(
    left: pd.DataFrame,
    right: pd.DataFrame,
    *,
    left_name: str,
    right_name: str,
    out_path: Path,
    time_limit: float,
    instance_metrics_csv: Path,
) -> None:
    """Sibling of :func:`plot_runtime_scatter` that colors points by family."""
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    install_tex_style()

    if left.empty or right.empty:
        print(f"No data for {left_name} or {right_name} — skipping family scatter.")
        return

    ldf = left[["instance", "problem_repo", "wall_time_s", "status"]].copy()
    ldf = ldf.rename(columns={"wall_time_s": "left_wall_s", "status": "left_status"})
    ldf["left_wall_s"] = ldf["left_wall_s"].fillna(time_limit)

    rdf = right[["instance", "problem_repo", "wall_time_s", "status"]].copy()
    rdf = rdf.rename(columns={"wall_time_s": "right_wall_s", "status": "right_status"})
    rdf["right_wall_s"] = rdf["right_wall_s"].fillna(time_limit)

    merged = ldf.merge(rdf, on=["instance", "problem_repo"], how="inner")
    if merged.empty:
        print(f"No overlapping ({left_name}, {right_name}) instances — skipping family scatter.")
        return

    metrics = load_instance_metrics(instance_metrics_csv)
    merged = merged.merge(metrics, on=["instance", "problem_repo"], how="left")

    fig, ax = plt.subplots(figsize=(7.6, 6.0))

    lo = max(1e-3, min(merged["left_wall_s"].min(), merged["right_wall_s"].min()) / 2)
    hi = max(merged["left_wall_s"].max(), merged["right_wall_s"].max()) * 2
    ax.plot([lo, hi], [lo, hi], color="grey", lw=1, ls="--", zorder=0)
    for k, style in ((5, ":"), (25, (0, (1, 1)))):
        ax.plot([lo, hi], [lo / k, hi / k], color="grey", lw=0.8, ls=style, alpha=0.7, zorder=0)
        ax.plot([lo, hi], [lo * k, hi * k], color="grey", lw=0.8, ls=style, alpha=0.7, zorder=0)
    ax.axvline(time_limit, color="#d62728", lw=1.2, ls="--", alpha=0.8, zorder=0)
    ax.axhline(time_limit, color="#d62728", lw=1.2, ls="--", alpha=0.8, zorder=0)

    families = sorted(merged["problem_repo"].dropna().unique())
    palette = plt.get_cmap("tab10").colors + plt.get_cmap("tab20").colors
    family_color = {fam: palette[i % len(palette)] for i, fam in enumerate(families)}

    degrees_present = sorted({int(d) for d in merged["max_degree"].dropna().unique()})
    for fam in families:
        fam_df = merged[merged["problem_repo"] == fam]
        color = family_color[fam]
        for deg in degrees_present:
            sub = fam_df[fam_df["max_degree"] == deg]
            if sub.empty:
                continue
            for hit_limit in (False, True):
                mask = (
                    sub["left_status"].astype(str).str.upper().ne("OPTIMAL")
                    | sub["right_status"].astype(str).str.upper().ne("OPTIMAL")
                )
                chunk = sub[mask if hit_limit else ~mask]
                if chunk.empty:
                    continue
                ax.scatter(
                    chunk["right_wall_s"], chunk["left_wall_s"],
                    color=[color], s=80, marker=degree_marker(deg),
                    edgecolor="crimson" if hit_limit else "black",
                    linewidth=1.6 if hit_limit else 0.5, zorder=3,
                )
        no_deg = fam_df[fam_df["max_degree"].isna()]
        if not no_deg.empty:
            ax.scatter(
                no_deg["right_wall_s"], no_deg["left_wall_s"],
                color=[color], s=70, marker="o",
                edgecolor="black", linewidth=0.5, zorder=3,
            )

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_xlabel(rf"{right_name} wall time (s)")
    ax.set_ylabel(rf"{left_name} wall time (s)")
    ax.grid(True, which="major", axis="both", alpha=0.3)
    ax.grid(False, which="minor")

    family_handles = [
        Line2D([0], [0], marker="o", color="w",
               markerfacecolor=family_color[fam], markeredgecolor="black",
               markersize=9, lw=0, label=fam.replace("_", r"\_"))
        for fam in families
    ]
    ref_handles = [
        Line2D([0], [0], color="grey", lw=1, ls="--", label=r"$y=x$"),
        Line2D([0], [0], color="grey", lw=0.8, ls=":", label=r"$5\times$ speedup"),
        Line2D([0], [0], color="grey", lw=0.8, ls=(0, (1, 1)), label=r"$25\times$ speedup"),
        Line2D([0], [0], color="#d62728", lw=1.2, ls="--", label=rf"time limit ({time_limit:g}s)"),
    ]
    degree_handles = [
        Line2D([0], [0], marker=degree_marker(deg), color="w",
               markerfacecolor="lightgrey", markeredgecolor="black",
               markersize=10, lw=0, label=f"degree {deg}")
        for deg in degrees_present
    ]
    tl_handle = Line2D(
        [0], [0], marker="o", color="w", markerfacecolor="lightgrey",
        markeredgecolor="crimson", markeredgewidth=1.6, markersize=10, lw=0,
        label="hit time limit",
    )
    fam_legend = ax.legend(handles=family_handles, fontsize=7,
                           title="Family", title_fontsize=8,
                           loc="upper left", bbox_to_anchor=(1.02, 1.0),
                           framealpha=0.95, borderaxespad=0.0)
    ax.add_artist(fam_legend)
    ax.legend(handles=ref_handles + degree_handles + [tl_handle],
              fontsize=7, loc="lower right", framealpha=0.95)

    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Pass the external family legend through ``bbox_extra_artists`` so
    # ``bbox_inches="tight"`` actually expands the saved figure to include it
    # — fig.tight_layout() alone ignores artists outside the axes.
    fig.savefig(out_path, bbox_inches="tight", bbox_extra_artists=[fam_legend])
    print(f"wrote {out_path}  [{len(merged)} instances, {len(families)} families]")


def plot_runtime_scatter_pair_by_family(
    pairs: list[tuple[pd.DataFrame, pd.DataFrame, str, str]],
    *,
    out_path: Path,
    time_limit: float,
    instance_metrics_csv: Path,
    title: str | None = None,
) -> None:
    """Side-by-side runtime scatters that share a single family legend.

    ``pairs`` is ``[(left_df, right_df, left_name, right_name), ...]``; each
    tuple becomes one subplot drawn with the same conventions as
    :func:`plot_runtime_scatter_by_family` (color = family, marker = max
    degree, dashed diagonal + 5×/25× speedup lines, red time-limit lines,
    crimson edge for runs that hit the time limit). One shared family legend
    sits to the right of the rightmost subplot; per-axes reference legends
    stay in the lower-right corner of each subplot.
    """
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    install_tex_style()

    if not pairs:
        print("plot_runtime_scatter_pair_by_family: empty pairs, skipping.")
        return

    # Merge each pair and collect into a list aligned with `pairs`.
    metrics = load_instance_metrics(instance_metrics_csv)
    merged_pairs: list[tuple[pd.DataFrame, str, str]] = []
    for left, right, left_name, right_name in pairs:
        if left.empty or right.empty:
            print(f"  skipping ({left_name}, {right_name}) — no data.")
            continue
        ldf = left[["instance", "problem_repo", "wall_time_s", "status"]].copy()
        ldf = ldf.rename(columns={"wall_time_s": "left_wall_s", "status": "left_status"})
        ldf["left_wall_s"] = ldf["left_wall_s"].fillna(time_limit)
        rdf = right[["instance", "problem_repo", "wall_time_s", "status"]].copy()
        rdf = rdf.rename(columns={"wall_time_s": "right_wall_s", "status": "right_status"})
        rdf["right_wall_s"] = rdf["right_wall_s"].fillna(time_limit)
        merged = ldf.merge(rdf, on=["instance", "problem_repo"], how="inner")
        if merged.empty:
            print(f"  no overlapping instances for ({left_name}, {right_name}) — skipping panel.")
            continue
        merged = merged.merge(metrics, on=["instance", "problem_repo"], how="left")
        merged_pairs.append((merged, left_name, right_name))

    if not merged_pairs:
        print("plot_runtime_scatter_pair_by_family: nothing to draw.")
        return

    # Shared axis limits across panels so the y=x diagonal stays comparable.
    lo = min(
        min(m["left_wall_s"].min(), m["right_wall_s"].min()) / 2
        for m, _, _ in merged_pairs
    )
    lo = max(1e-3, lo)
    hi = max(
        max(m["left_wall_s"].max(), m["right_wall_s"].max()) * 2
        for m, _, _ in merged_pairs
    )

    # Family color is shared across panels using the union of families.
    all_families = sorted({
        fam
        for merged, _, _ in merged_pairs
        for fam in merged["problem_repo"].dropna().unique()
    })
    palette = plt.get_cmap("tab10").colors + plt.get_cmap("tab20").colors
    family_color = {fam: palette[i % len(palette)] for i, fam in enumerate(all_families)}

    all_degrees = sorted({
        int(d)
        for merged, _, _ in merged_pairs
        for d in merged["max_degree"].dropna().unique()
    })

    n = len(merged_pairs)
    fig, axes = plt.subplots(1, n, figsize=(6.0 * n, 7.5),
                             sharex=False, sharey=False, squeeze=False,
                             gridspec_kw={"wspace": 0.28})
    axes = axes[0]

    for ax, (merged, left_name, right_name) in zip(axes, merged_pairs):
        ax.plot([lo, hi], [lo, hi], color="grey", lw=1, ls="--", zorder=0)
        for k, style in ((5, ":"), (25, (0, (1, 1)))):
            ax.plot([lo, hi], [lo / k, hi / k], color="grey", lw=0.8, ls=style, alpha=0.7, zorder=0)
            ax.plot([lo, hi], [lo * k, hi * k], color="grey", lw=0.8, ls=style, alpha=0.7, zorder=0)
        ax.axvline(time_limit, color="#d62728", lw=1.2, ls="--", alpha=0.8, zorder=0)
        ax.axhline(time_limit, color="#d62728", lw=1.2, ls="--", alpha=0.8, zorder=0)

        families = sorted(merged["problem_repo"].dropna().unique())
        for fam in families:
            fam_df = merged[merged["problem_repo"] == fam]
            color = family_color[fam]
            for deg in all_degrees:
                sub = fam_df[fam_df["max_degree"] == deg]
                if sub.empty:
                    continue
                for hit_limit in (False, True):
                    mask = (
                        sub["left_status"].astype(str).str.upper().ne("OPTIMAL")
                        | sub["right_status"].astype(str).str.upper().ne("OPTIMAL")
                    )
                    chunk = sub[mask if hit_limit else ~mask]
                    if chunk.empty:
                        continue
                    ax.scatter(
                        chunk["right_wall_s"], chunk["left_wall_s"],
                        color=[color], s=80, marker=degree_marker(deg),
                        edgecolor="crimson" if hit_limit else "black",
                        linewidth=1.6 if hit_limit else 0.5, zorder=3,
                    )
            no_deg = fam_df[fam_df["max_degree"].isna()]
            if not no_deg.empty:
                ax.scatter(
                    no_deg["right_wall_s"], no_deg["left_wall_s"],
                    color=[color], s=70, marker="o",
                    edgecolor="black", linewidth=0.5, zorder=3,
                )

        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_xlabel(rf"{right_name} wall time (s)")
        ax.set_ylabel(rf"{left_name} wall time (s)")
        ax.grid(True, which="major", axis="both", alpha=0.3)
        ax.grid(False, which="minor")
        ax.set_box_aspect(1)

    # Single shared reference legend (shapes, speedup, time limit) — drawn
    # once for the whole figure rather than once per panel.
    ref_handles = [
        Line2D([0], [0], color="grey", lw=1, ls="--", label=r"$y=x$"),
        Line2D([0], [0], color="grey", lw=0.8, ls=":", label=r"$5\times$"),
        Line2D([0], [0], color="grey", lw=0.8, ls=(0, (1, 1)), label=r"$25\times$"),
        Line2D([0], [0], color="#d62728", lw=1.2, ls="--",
               label=rf"limit ({time_limit:g}s)"),
    ] + [
        Line2D([0], [0], marker=degree_marker(deg), color="w",
               markerfacecolor="lightgrey", markeredgecolor="black",
               markersize=9, lw=0, label=f"deg {deg}")
        for deg in all_degrees
    ] + [
        Line2D([0], [0], marker="o", color="w", markerfacecolor="lightgrey",
               markeredgecolor="crimson", markeredgewidth=1.6, markersize=9,
               lw=0, label="hit limit"),
    ]
    ref_legend = fig.legend(
        handles=ref_handles, fontsize=8,
        loc="lower center", bbox_to_anchor=(0.5, 0.06),
        ncols=len(ref_handles),
        framealpha=0.95, borderaxespad=0.0,
    )

    # Shared family legend below the panels (one horizontal row across the
    # full figure width). This leaves the entire horizontal extent for the
    # scatter axes rather than reserving a right-hand strip for a vertical
    # legend.
    family_handles = [
        Line2D([0], [0], marker="o", color="w",
               markerfacecolor=family_color[fam], markeredgecolor="black",
               markersize=9, lw=0, label=fam.replace("_", r"\_"))
        for fam in all_families
    ]
    fam_legend = fig.legend(
        handles=family_handles, fontsize=9,
        title="Family", title_fontsize=10,
        loc="lower center", bbox_to_anchor=(0.5, -0.02),
        ncols=min(len(all_families), 6),
        framealpha=0.95, borderaxespad=0.0,
    )

    # Reserve space at the bottom for both shared legends.
    bottom_margin = 0.17
    if title is not None:
        fig.suptitle(title, fontsize=12)
        fig.tight_layout(rect=[0, bottom_margin, 1, 0.96])
    else:
        fig.tight_layout(rect=[0, bottom_margin, 1, 1.0])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight", bbox_extra_artists=[fam_legend, ref_legend])
    n_inst = sum(len(m) for m, _, _ in merged_pairs)
    print(f"wrote {out_path}  [{n} panel(s), {n_inst} total instance points, {len(all_families)} families]")


def plot_gap_scatter(
    left: pd.DataFrame,
    right: pd.DataFrame,
    *,
    left_name: str,
    right_name: str,
    out_path: Path,
    time_limit: float,
    instance_metrics_csv: Path,
) -> None:
    """Per-instance final-gap scatter, colored by problem family.

    Both axes are percent gaps. Any run exceeding ``time_limit`` is treated
    as TimeLimit when its gap is computed. Marker shape encodes ``max_degree``.
    """
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    install_tex_style()

    if left.empty or right.empty:
        print(f"No data for {left_name} or {right_name} — skipping gap scatter.")
        return

    def _frame(df: pd.DataFrame, solver: str, suffix: str) -> pd.DataFrame:
        records: list[dict] = []
        for _, r in df.iterrows():
            rt = r.get("wall_time_s")
            status = str(r.get("status", "")).upper()
            try:
                rt_f = float(rt) if rt is not None and not pd.isna(rt) else None
            except (TypeError, ValueError):
                rt_f = None
            if rt_f is not None and rt_f > time_limit:
                effective = "TIMELIMIT"
            elif status in ("TIMELIMIT", "TIME_LIMIT"):
                effective = "TIMELIMIT"
            elif status == "OPTIMAL":
                effective = "OPTIMAL"
            else:
                effective = status or "UNKNOWN"
            gap = row_gap_pct(r, solver, effective)
            records.append(
                {
                    "instance": r.get("instance"),
                    "problem_repo": r.get("problem_repo"),
                    f"gap_{suffix}": gap,
                    f"status_{suffix}": effective,
                }
            )
        return pd.DataFrame(records)

    ldf = _frame(left, left_name, "left")
    rdf = _frame(right, right_name, "right")
    merged = ldf.merge(rdf, on=["instance", "problem_repo"], how="inner")
    # ``row_gap_pct`` can return ``inf`` when a solver hit the time limit
    # without ever finding a feasible incumbent. Treat those alongside NaN.
    merged = merged.replace([np.inf, -np.inf], np.nan).dropna(
        subset=["gap_left", "gap_right"]
    )
    if merged.empty:
        print(f"No overlapping instances with valid gaps for ({left_name}, {right_name}).")
        return

    metrics = load_instance_metrics(instance_metrics_csv)
    merged = merged.merge(metrics, on=["instance", "problem_repo"], how="left")

    fig, ax = plt.subplots(figsize=(7.6, 6.0))

    max_g = float(max(merged["gap_left"].max(), merged["gap_right"].max(), 1.0))
    # Symlog keeps the (0, 0) cluster of optimal/near-optimal solves readable
    # while still spreading out instances with thousand-percent gaps.
    linthresh = 0.1
    diag = [0.0] + list(v for v in (linthresh, 1, 10, 100, 1000, max_g) if v <= max_g)
    ax.plot(diag, diag, color="grey", lw=1, ls="--", zorder=0)
    ax.axvline(0, color="#2ca02c", lw=1.2, ls="--", alpha=0.8, zorder=0)
    ax.axhline(0, color="#2ca02c", lw=1.2, ls="--", alpha=0.8, zorder=0)

    families = sorted(merged["problem_repo"].dropna().unique())
    palette = plt.get_cmap("tab10").colors + plt.get_cmap("tab20").colors
    family_color = {fam: palette[i % len(palette)] for i, fam in enumerate(families)}

    degrees_present = sorted({int(d) for d in merged["max_degree"].dropna().unique()})
    for fam in families:
        fam_df = merged[merged["problem_repo"] == fam]
        color = family_color[fam]
        for deg in degrees_present:
            sub = fam_df[fam_df["max_degree"] == deg]
            if sub.empty:
                continue
            ax.scatter(
                sub["gap_right"], sub["gap_left"],
                color=[color], s=80, marker=degree_marker(deg),
                edgecolor="black", linewidth=0.5, zorder=3,
            )
        no_deg = fam_df[fam_df["max_degree"].isna()]
        if not no_deg.empty:
            ax.scatter(
                no_deg["gap_right"], no_deg["gap_left"],
                color=[color], s=70, marker="o",
                edgecolor="black", linewidth=0.5, zorder=3,
            )

    ax.set_xscale("symlog", linthresh=linthresh)
    ax.set_yscale("symlog", linthresh=linthresh)
    upper = max(max_g * 1.2, linthresh * 10)
    lower = -linthresh * 0.2  # tiny buffer so the gap = 0 line stays visible
    ax.set_xlim(lower, upper)
    ax.set_ylim(lower, upper)
    ax.set_xlabel(rf"{right_name} final gap (\%)")
    ax.set_ylabel(rf"{left_name} final gap (\%)")
    ax.grid(True, which="major", alpha=0.3)

    family_handles = [
        Line2D([0], [0], marker="o", color="w",
               markerfacecolor=family_color[fam], markeredgecolor="black",
               markersize=9, lw=0, label=fam.replace("_", r"\_"))
        for fam in families
    ]
    ref_handles = [
        Line2D([0], [0], color="grey", lw=1, ls="--", label=r"$y=x$"),
        Line2D([0], [0], color="#2ca02c", lw=1.2, ls="--", label="gap = 0"),
    ]
    degree_handles = [
        Line2D([0], [0], marker=degree_marker(deg), color="w",
               markerfacecolor="lightgrey", markeredgecolor="black",
               markersize=10, lw=0, label=f"degree {deg}")
        for deg in degrees_present
    ]
    fam_legend = ax.legend(handles=family_handles, fontsize=7,
                           title="Family", title_fontsize=8,
                           loc="upper left", bbox_to_anchor=(1.02, 1.0),
                           framealpha=0.95, borderaxespad=0.0)
    ax.add_artist(fam_legend)
    ax.legend(handles=ref_handles + degree_handles,
              fontsize=7, loc="lower right", framealpha=0.95)

    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight", bbox_extra_artists=[fam_legend])
    print(f"wrote {out_path}  [{len(merged)} instances, {len(families)} families]")


def plot_best_bound_scatter(
    left: pd.DataFrame,
    right: pd.DataFrame,
    *,
    left_name: str,
    right_name: str,
    out_path: Path,
    instance_metrics_csv: Path,
) -> None:
    """Scatter the two solvers' final dual bounds, one point per instance.

    For minimization, a *larger* best-bound is tighter; the dashed ``y=x``
    reference line splits points into "tighter on the left axis" (above) vs
    "tighter on the right axis" (below). Points are colored by family.
    Instances where either solver did not report a finite dual bound are
    dropped from the plot rather than silently substituted.
    """
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    install_tex_style()

    if left.empty or right.empty:
        print(f"No data for {left_name} or {right_name} — skipping bound scatter.")
        return

    ldf = left[["instance", "problem_repo", "best_bound"]].copy()
    ldf = ldf.rename(columns={"best_bound": "left_bb"})
    rdf = right[["instance", "problem_repo", "best_bound"]].copy()
    rdf = rdf.rename(columns={"best_bound": "right_bb"})
    merged = ldf.merge(rdf, on=["instance", "problem_repo"], how="inner")
    merged = merged.dropna(subset=["left_bb", "right_bb"])
    if merged.empty:
        print(f"No overlapping finite dual bounds for ({left_name}, {right_name}) "
              f"— skipping bound scatter.")
        return

    metrics = load_instance_metrics(instance_metrics_csv)
    merged = merged.merge(metrics, on=["instance", "problem_repo"], how="left")

    fig, ax = plt.subplots(figsize=(7.6, 6.0))

    lo = float(min(merged["left_bb"].min(), merged["right_bb"].min()))
    hi = float(max(merged["left_bb"].max(), merged["right_bb"].max()))
    pad = max((hi - lo) * 0.05, abs(hi) * 1e-3, 1e-6)
    lo -= pad
    hi += pad
    ax.plot([lo, hi], [lo, hi], color="grey", lw=1, ls="--", zorder=0, label=r"$y=x$")

    families = sorted(merged["problem_repo"].dropna().unique())
    palette = plt.get_cmap("tab10").colors + plt.get_cmap("tab20").colors
    family_color = {fam: palette[i % len(palette)] for i, fam in enumerate(families)}

    for fam in families:
        sub = merged[merged["problem_repo"] == fam]
        if sub.empty:
            continue
        ax.scatter(
            sub["right_bb"], sub["left_bb"],
            color=[family_color[fam]], s=70, marker="o",
            edgecolor="black", linewidth=0.5, zorder=3,
        )

    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_xlabel(rf"{right_name} best bound")
    ax.set_ylabel(rf"{left_name} best bound")
    ax.grid(True, which="major", alpha=0.3)

    family_handles = [
        Line2D([0], [0], marker="o", color="w",
               markerfacecolor=family_color[fam], markeredgecolor="black",
               markersize=9, lw=0, label=fam.replace("_", r"\_"))
        for fam in families
    ]
    ref_handles = [
        Line2D([0], [0], color="grey", lw=1, ls="--", label=r"$y=x$"),
    ]
    fam_legend = ax.legend(handles=family_handles, fontsize=7,
                           title="Family", title_fontsize=8,
                           loc="upper left", bbox_to_anchor=(1.02, 1.0),
                           framealpha=0.95, borderaxespad=0.0)
    ax.add_artist(fam_legend)
    ax.legend(handles=ref_handles, fontsize=7,
              loc="lower right", framealpha=0.95)

    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight", bbox_extra_artists=[fam_legend])
    print(f"wrote {out_path}  [{len(merged)} instances, {len(families)} families]")
