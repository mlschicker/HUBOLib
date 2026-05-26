"""Per-instance bound-evolution plots: incumbent (solid) and best bound
(dashed) over wall time, shaded for the gap between them. Drawn per family
both as a grid overview and as one PDF per instance.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pandas as pd

from plot_modules.solver_shared import (
    SOLVER_COLORS,
    SOLVER_ORDER,
    install_tex_style,
    instance_sort_key,
    solver_display,
)

# benchlib parsers live one level up.
_REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO_ROOT / "misc"))
from benchlib.hues_log import parse_hues_log  # noqa: E402
from benchlib.qbpp_log import parse_qbpp_log  # noqa: E402
from benchlib.scip_log import parse_scip_log  # noqa: E402


def _collect_bounds_trajectories(
    repo: Path,
) -> dict[str, dict[str, pd.DataFrame]]:
    """For one problem repo, return ``{instance: {solver: trajectory_df}}``.

    Each trajectory DataFrame uses the schema ``(time_s, incumbent,
    best_bound)`` where ``best_bound`` is NaN for solvers/phases without one.
    """
    out: dict[str, dict[str, pd.DataFrame]] = {}

    for sub, label in (("hues", "HUES"), ("hues_sg", "HUES-SG")):
        hues_dir = repo / "results" / sub / "logs"
        if not hues_dir.is_dir():
            continue
        for log in sorted(hues_dir.glob("*.log")):
            run = parse_hues_log(log)
            if run.progress.empty:
                continue
            traj = run.progress[["time_s", "incumbent", "best_bound"]].copy()
            traj = traj.sort_values("time_s")
            out.setdefault(run.instance, {})[label] = traj

    qbpp_dir = repo / "results" / "qbpp" / "logs"
    if qbpp_dir.is_dir():
        for log in sorted(qbpp_dir.glob("*.log")):
            run = parse_qbpp_log(log)
            if run.progress.empty:
                continue
            traj = pd.DataFrame(
                {
                    "time_s": run.progress["tts_s"],
                    "incumbent": run.progress["energy"],
                    "best_bound": float("nan"),
                }
            ).sort_values("time_s")
            out.setdefault(run.instance, {})["QBPP"] = traj

    scip_dir = repo / "results" / "scip" / "logs"
    if scip_dir.is_dir():
        for log in sorted(scip_dir.glob("*.log")):
            run = parse_scip_log(log)
            if run.progress.empty:
                continue
            traj = run.progress[["time_s", "incumbent", "best_bound"]].copy()
            traj = traj.sort_values("time_s")
            out.setdefault(run.instance, {})["SCIP"] = traj

    gurobi_dir = repo / "results" / "gurobi" / "logs"
    if gurobi_dir.is_dir():
        try:
            import gurobi_logtools as glt
        except ImportError:
            glt = None  # type: ignore[assignment]
        if glt is not None:
            for log in sorted(gurobi_dir.glob("*.log")):
                try:
                    result = glt.parse(str(log))
                    nodelog = result.progress("nodelog")
                except Exception:  # noqa: BLE001
                    continue
                if nodelog is None or nodelog.empty:
                    continue
                cols_present = {"Time", "Incumbent", "BestBd"} & set(nodelog.columns)
                if "Time" not in cols_present:
                    continue
                traj = nodelog[list(cols_present)].copy()
                traj = traj.rename(
                    columns={"Time": "time_s", "Incumbent": "incumbent", "BestBd": "best_bound"}
                )
                if "incumbent" not in traj.columns:
                    traj["incumbent"] = float("nan")
                if "best_bound" not in traj.columns:
                    traj["best_bound"] = float("nan")
                traj = traj.dropna(subset=["time_s"]).sort_values("time_s")
                out.setdefault(log.stem, {})["Gurobi"] = traj

    return out


def _draw_bounds_axes(
    ax,
    instance_trajs: dict[str, pd.DataFrame],
    time_limit: float,
    show_legend: bool = True,
) -> None:
    """Render upper/lower bound trajectories for one instance onto ``ax``."""
    import numpy as np

    have_data = False
    y_min: float | None = None
    y_max: float | None = None

    for solver in SOLVER_ORDER:
        traj = instance_trajs.get(solver)
        if traj is None or traj.empty:
            continue
        color = SOLVER_COLORS.get(solver, "black")

        inc = traj.dropna(subset=["incumbent"]).sort_values("time_s")
        bb = traj.dropna(subset=["best_bound"]).sort_values("time_s")
        bb = bb[bb["best_bound"].abs() != float("inf")]
        # Enforce monotonicity (minimisation): cummin for incumbent, cummax
        # for best_bound. HUES emits per-warm-start incumbents which would
        # otherwise bounce the plotted line.
        if not inc.empty:
            inc = inc.assign(incumbent=inc["incumbent"].cummin())
        if not bb.empty:
            bb = bb.assign(best_bound=bb["best_bound"].cummax())

        if not inc.empty:
            ax.step(
                inc["time_s"].clip(lower=1e-3), inc["incumbent"],
                where="post", color=color, lw=1.6,
                label=f"{solver_display(solver)} upper",
            )
            have_data = True
            y_min = min(y_min, inc["incumbent"].min()) if y_min is not None else inc["incumbent"].min()
            y_max = max(y_max, inc["incumbent"].max()) if y_max is not None else inc["incumbent"].max()

        if not bb.empty:
            ax.step(
                bb["time_s"].clip(lower=1e-3), bb["best_bound"],
                where="post", color=color, lw=1.4, ls="--",
                label=f"{solver_display(solver)} lower",
            )
            y_min = min(y_min, bb["best_bound"].min()) if y_min is not None else bb["best_bound"].min()
            y_max = max(y_max, bb["best_bound"].max()) if y_max is not None else bb["best_bound"].max()

            # Shade the gap between incumbent and best_bound on a common grid.
            inc_for_fill = inc[~inc["incumbent"].abs().eq(float("inf"))]
            if not inc_for_fill.empty:
                grid = (
                    pd.concat([inc_for_fill["time_s"], bb["time_s"]])
                    .sort_values()
                    .drop_duplicates()
                    .to_numpy()
                )
                inc_at = (
                    inc_for_fill.drop_duplicates(subset="time_s", keep="last")
                    .set_index("time_s")["incumbent"]
                    .reindex(grid, method="ffill")
                )
                bb_at = (
                    bb.drop_duplicates(subset="time_s", keep="last")
                    .set_index("time_s")["best_bound"]
                    .reindex(grid, method="ffill")
                )
                mask = inc_at.notna() & bb_at.notna()
                if mask.any():
                    g = grid[mask.to_numpy()]
                    ax.fill_between(
                        np.clip(g, 1e-3, None),
                        bb_at[mask].to_numpy(),
                        inc_at[mask].to_numpy(),
                        step="post", color=color, alpha=0.12, linewidth=0,
                    )

    if not have_data:
        ax.text(0.5, 0.5, "no trajectory data", ha="center", va="center",
                transform=ax.transAxes)
        return

    # Anchor y_min to the second-tightest solver's lowest best_bound when
    # multiple solvers report a bound. SCIP's LP relaxation can start an order
    # of magnitude looser than Gurobi's, which would otherwise crush detail
    # in the converged region.
    per_solver_bb_min: list[float] = []
    for solver in SOLVER_ORDER:
        traj = instance_trajs.get(solver)
        if traj is None or traj.empty:
            continue
        bb_series = traj["best_bound"].dropna()
        bb_series = bb_series[bb_series.abs() != float("inf")]
        if not bb_series.empty:
            per_solver_bb_min.append(float(bb_series.min()))
    if y_min is not None and y_max is not None and len(per_solver_bb_min) >= 2:
        anchor_bb_min = sorted(per_solver_bb_min, reverse=True)[1]
        if anchor_bb_min > y_min:
            span = max(y_max - anchor_bb_min, abs(y_max) * 0.1, 1.0)
            ax.set_ylim(anchor_bb_min - 0.10 * span, y_max + 0.05 * span)

    ax.axvline(time_limit, color="black", lw=0.8, ls=":", alpha=0.6)
    ax.set_xscale("log")
    ax.set_xlabel(r"Wall time (s)")
    ax.set_ylabel(r"Objective")
    ax.grid(True, which="major", axis="both", alpha=0.3)
    ax.grid(False, which="minor")

    if show_legend:
        ax.legend(fontsize=8, loc="best")


def plot_bounds_evolution(
    repos: list[Path],
    out_dir: Path,
    time_limit: float,
    write_per_instance: bool = True,
    write_family_grid: bool = True,
) -> None:
    """Per-instance bound-evolution plots + family grid overview.

    Per-instance plots land in ``<out_dir>/<family>/<instance>.pdf``;
    the family overview is ``<out_dir>/grid_<family>.pdf``.
    """
    import matplotlib.pyplot as plt

    install_tex_style()
    out_dir.mkdir(parents=True, exist_ok=True)

    for repo in repos:
        fam = repo.name
        instance_trajs = _collect_bounds_trajectories(repo)
        if not instance_trajs:
            continue

        instances = sorted(
            instance_trajs.keys(),
            key=lambda inst: instance_sort_key(fam, inst),
        )

        if write_per_instance:
            fam_dir = out_dir / fam
            fam_dir.mkdir(parents=True, exist_ok=True)
            for inst in instances:
                fig, ax = plt.subplots(figsize=(6.4, 4.4))
                _draw_bounds_axes(ax, instance_trajs[inst], time_limit, show_legend=True)
                fig.tight_layout()
                out_path = fam_dir / f"{inst}.pdf"
                fig.savefig(out_path)
                plt.close(fig)
            print(f"wrote {fam_dir}/  [{len(instances)} per-instance plots]")

        if write_family_grid and len(instances) > 1:
            ncols = min(4, len(instances))
            nrows = math.ceil(len(instances) / ncols)
            fig, axes = plt.subplots(
                nrows, ncols,
                figsize=(3.6 * ncols, 2.6 * nrows),
                sharex=False, sharey=False,
            )
            axes_flat = axes.flatten() if hasattr(axes, "flatten") else [axes]
            for ax, inst in zip(axes_flat, instances):
                _draw_bounds_axes(ax, instance_trajs[inst], time_limit, show_legend=False)
                ax.set_title(inst, fontsize=8)
                ax.set_xlabel("")
                ax.set_ylabel("")
                ax.tick_params(labelsize=7)
            for ax in axes_flat[len(instances) :]:
                ax.axis("off")
            handles_seen: dict[str, object] = {}
            for ax in axes_flat[: len(instances)]:
                for h, lab in zip(*ax.get_legend_handles_labels()):
                    if lab not in handles_seen:
                        handles_seen[lab] = h
            if handles_seen:
                fig.legend(
                    handles_seen.values(), handles_seen.keys(),
                    loc="lower center", ncol=min(len(handles_seen), 6),
                    fontsize=8, frameon=False, bbox_to_anchor=(0.5, -0.01),
                )
            fig.supxlabel(r"Wall time (s)", fontsize=9)
            fig.supylabel(r"Objective", fontsize=9)
            fig.tight_layout(rect=(0, 0.03, 1, 1.0))

            grid_path = out_dir / f"grid_{fam}.pdf"
            fig.savefig(grid_path)
            plt.close(fig)
            print(f"wrote {grid_path}")
