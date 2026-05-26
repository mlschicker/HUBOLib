"""Cactus plots aggregating instances over (a subset of) problem families.

A cactus point ``(t_k, k)`` means: a solver finished ``k`` instances within
``t_k`` seconds, after sorting solved instances by their wall time (or TTS).
Unsolved instances stay off the curve and are reported in the legend as
``solved/total``.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from plot_modules.solver_shared import (
    SOLVER_COLORS,
    SOLVER_LINESTYLES,
    degree_marker,
    install_tex_style,
    load_instance_metrics,
    solved_mask,
    solver_display,
)


# Families whose instances lump multiple problem variants under one repo.
# When a family is in this map, we emit one cactus plot per variant rather
# than mixing them into a single curve.
_CACTUS_SUBGROUPS: dict[str, list[tuple[str, "callable[[str], bool]"]]] = {
    "02-labs-golay": [
        ("_labs", lambda name: isinstance(name, str) and name.startswith("labs_")),
        ("_golay", lambda name: isinstance(name, str) and name.startswith("golay_")),
    ],
}


def _cactus_subgroups(fam: str):
    return _CACTUS_SUBGROUPS.get(fam, [("", None)])


def plot_cactus_per_family(
    solver_frames: dict[str, pd.DataFrame],
    out_dir: Path,
    time_limit: float,
    instance_metrics_csv: Path | None = None,
    time_col: str = "wall_time_s",
    time_label: str = "Wall time (s)",
    name_suffix: str = "",
) -> None:
    """One cactus plot per problem family; every solver shown together."""
    import matplotlib.pyplot as plt
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MaxNLocator

    install_tex_style()

    metrics = (
        load_instance_metrics(instance_metrics_csv)
        if instance_metrics_csv is not None
        else pd.DataFrame(columns=["instance", "problem_repo", "max_degree", "n_vars_hubo"])
    )
    cmap = plt.get_cmap("viridis")

    families = sorted(
        {
            fam
            for df in solver_frames.values()
            if not df.empty
            for fam in df["problem_repo"].dropna().unique()
        }
    )
    if not families:
        print("No solver data — skipping cactus plots.")
        return

    colors = dict(SOLVER_COLORS)
    out_dir.mkdir(parents=True, exist_ok=True)

    for fam in families:
      for sub_suffix, instance_filter in _cactus_subgroups(fam):
        fig, ax = plt.subplots(figsize=(10, 5))

        nvar_pool: list[float] = []
        for df in solver_frames.values():
            if df.empty:
                continue
            sub = df[df["problem_repo"] == fam]
            if instance_filter is not None:
                sub = sub[sub["instance"].apply(instance_filter)]
            if sub.empty:
                continue
            joined = sub.merge(metrics, on=["instance", "problem_repo"], how="left")
            nv = joined["n_vars_hubo"].fillna(joined.get("n_vars"))
            nvar_pool.extend(float(v) for v in nv.dropna())
        if nvar_pool:
            nv_min, nv_max = min(nvar_pool), max(nvar_pool)
        else:
            nv_min, nv_max = 0.0, 1.0
        norm = Normalize(vmin=nv_min, vmax=max(nv_max, nv_min + 1))

        had_any = False
        degrees_seen: set[int] = set()
        for solver_name, df in solver_frames.items():
            if df.empty:
                continue
            sub = df[df["problem_repo"] == fam].copy()
            if instance_filter is not None:
                sub = sub[sub["instance"].apply(instance_filter)]
            total = len(sub)
            if total == 0:
                continue
            solved = sub[solved_mask(sub) & sub[time_col].notna()].copy()
            solved = solved.merge(metrics, on=["instance", "problem_repo"], how="left")
            solved["n_vars_plot"] = solved["n_vars_hubo"].fillna(solved["n_vars"]).astype(float)
            solved = solved.sort_values(time_col)
            n_solved = len(solved)

            label = f"{solver_display(solver_name)} ({n_solved}/{total})"
            line_color = colors.get(solver_name, "black")
            line_style = SOLVER_LINESTYLES.get(solver_name, "-")

            if n_solved == 0:
                ax.plot([], [], color=line_color, lw=2, ls=line_style,
                        label=label, marker="o")
                continue

            times = solved[time_col].to_numpy()
            ks = list(range(1, n_solved + 1))
            ax.step(times, ks, where="post", color=line_color, lw=1.8,
                    ls=line_style, label=label, zorder=2)

            degrees = solved["max_degree"].to_numpy()
            nvars = solved["n_vars_plot"].to_numpy()
            for t, k, deg, nv in zip(times, ks, degrees, nvars):
                if pd.isna(deg):
                    marker = "o"
                else:
                    marker = degree_marker(int(deg))
                    degrees_seen.add(int(deg))
                face = cmap(norm(nv)) if not pd.isna(nv) else "lightgrey"
                ax.scatter([t], [k], c=[face], s=70, marker=marker,
                           edgecolor="none", linewidth=0, zorder=3)
            had_any = True

        if not had_any:
            plt.close(fig)
            continue

        ax.axvline(time_limit, color="black", lw=0.8, ls=":", alpha=0.6)
        ax.set_xscale("log")
        ax.set_xlabel(time_label)
        ax.set_ylabel(r"Instances solved")
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        ax.grid(True, which="major", axis="both", alpha=0.3)
        ax.grid(False, which="minor")

        if nv_max > nv_min:
            sm = ScalarMappable(norm=norm, cmap=cmap)
            sm.set_array([])
            cbar = fig.colorbar(sm, ax=ax, pad=0.02, fraction=0.045)
            cbar.set_label(r"Number of variables $n$")

        solver_legend = ax.legend(fontsize=9, loc="upper left")
        ax.add_artist(solver_legend)

        shape_handles = [
            Line2D([0], [0], marker=degree_marker(deg), color="w",
                   markerfacecolor="lightgrey", markeredgecolor="black",
                   markersize=10, lw=0, label=f"degree {deg}")
            for deg in sorted(degrees_seen)
        ]
        shape_handles.append(
            Line2D([0], [0], color="black", lw=0.8, ls=":",
                   label=rf"time limit ({time_limit:g}s)")
        )
        if shape_handles:
            ax.legend(handles=shape_handles, fontsize=8, loc="lower right",
                      framealpha=0.95)

        fig.tight_layout()
        out_path = out_dir / f"cactus_{fam}{sub_suffix}{name_suffix}.pdf"
        fig.savefig(out_path)
        plt.close(fig)
        print(f"wrote {out_path}")


def plot_cactus_overall(
    solver_frames: dict[str, pd.DataFrame],
    out_dir: Path,
    time_limit: float,
    instance_metrics_csv: Path | None = None,
    out_name: str = "cactus_overall",
    subset_label: str = "all families",
    time_col: str = "wall_time_s",
    time_label: str = "Wall time (s)",
) -> None:
    """One cactus plot aggregating across (a subset of) families.

    ``solver_frames`` should already be filtered to the desired family
    subset; ``subset_label`` only controls the ylabel annotation.
    """
    del instance_metrics_csv  # kept for symmetry with the per-family variant

    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MaxNLocator

    install_tex_style()

    colors = dict(SOLVER_COLORS)

    fig, ax = plt.subplots(figsize=(10, 5))
    had_any = False

    for solver_name, df in solver_frames.items():
        if df.empty:
            continue
        total = len(df)
        if total == 0:
            continue
        solved = df[solved_mask(df) & df[time_col].notna()].copy()
        solved = solved.sort_values(time_col)
        n_solved = len(solved)

        label = f"{solver_display(solver_name)} ({n_solved}/{total})"
        line_color = colors.get(solver_name, "black")
        line_style = SOLVER_LINESTYLES.get(solver_name, "-")

        if n_solved == 0:
            ax.plot([], [], color=line_color, lw=2, ls=line_style, label=label)
            continue

        times = solved[time_col].to_numpy()
        ks = list(range(1, n_solved + 1))
        ax.step(times, ks, where="post", color=line_color, lw=1.8,
                ls=line_style, label=label, zorder=2)
        had_any = True

    if not had_any:
        plt.close(fig)
        print("No solver data — skipping overall cactus plot.")
        return

    ax.axvline(time_limit, color="black", lw=0.8, ls=":", alpha=0.6)
    ax.set_xscale("log")
    ax.set_xlabel(time_label)
    ax.set_ylabel(rf"Instances solved ({subset_label})")
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.grid(True, which="major", axis="both", alpha=0.3)
    ax.grid(False, which="minor")

    solver_legend = ax.legend(fontsize=9, loc="upper left")
    ax.add_artist(solver_legend)

    ax.legend(
        handles=[Line2D([0], [0], color="black", lw=0.8, ls=":",
                        label=rf"time limit ({time_limit:g}s)")],
        fontsize=8, loc="lower right", framealpha=0.95,
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    out_path = out_dir / f"{out_name}.pdf"
    fig.savefig(out_path)
    plt.close(fig)
    print(f"wrote {out_path}")
