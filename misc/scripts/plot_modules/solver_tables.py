"""Generate per-family LaTeX result tables (runtime + objective columns).

Each table is one ``.tex`` file under ``out_dir``, ready for ``\\input{...}``.
Highlighting in bold marks the row's best objective and the fastest TTS
among solvers that reached that best objective.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from plot_modules.solver_shared import (
    FAMILY_LABEL,
    as_float,
    instance_sort_key,
    latex_escape,
    lead_cells,
    lead_header,
    n_group_value,
    row_gap_pct,
    solver_display,
)


# Per-solver metric column sets. Iteration order in ``_write_metric_tables``
# is taken from each dict's insertion order, so column ordering is encoded
# here rather than via the global ``SOLVER_ORDER``.
_RUNTIME_METRICS: dict[str, tuple[str, ...]] = {
    "HUES":    ("runtime", "tts"),
    "HUES-SG": ("runtime", "tts"),
    "QBPP":    ("runtime", "tts"),
    "SCIP":    ("runtime", "tts"),
    "Gurobi":  ("runtime", "tts"),
}
# Companion runtime table covering the spin-formulation solvers plus Xpress.
# Written separately so the main runtime table stays narrow; families with
# none of these solvers are skipped automatically.
_RUNTIME_SPIN_METRICS: dict[str, tuple[str, ...]] = {
    "Gurobi-spin": ("runtime", "tts"),
    "SCIP-spin":   ("runtime", "tts"),
    "Xpress":      ("runtime", "tts"),
    "Xpress-spin": ("runtime", "tts"),
}
_OBJ_METRICS: dict[str, tuple[str, ...]] = {
    "HUES":    ("tts", "obj"),
    "HUES-SG": ("tts", "obj"),
    "QBPP":    ("tts", "obj"),
    "SCIP":    ("tts", "obj"),
    "Gurobi":  ("tts", "obj"),
}
_METRIC_HEADERS: dict[str, str] = {
    "runtime": "T (s)",
    "tts": "TTS (s)",
    "gap": "Gap",
    "obj": "Obj",
}
_OPT_MARKER = r"$^{\star}$"  # appended to obj cells when the optimum was proved
_OBJ_RTOL = 1e-5  # tolerance for "equal objective" across solvers


# ---------------------------------------------------------------------------
# Cell formatters
# ---------------------------------------------------------------------------

def _fmt_seconds(v: float | None) -> str:
    # Uniform 2-decimal formatting across all magnitudes so a single row never
    # mixes "0.000" (3 dp), "9.23" (2 dp), and "1800.0" (1 dp).
    if v is None or pd.isna(v):
        return "---"
    return f"{v:.2f}"


def _fmt_gap(v: float | None) -> str:
    if v is None or pd.isna(v):
        return "---"
    if v == float("inf"):
        return r"$\infty$\%"
    if v == float("-inf"):
        return r"$-\infty$\%"
    if v == 0.0:
        return r"0.00\%"
    if v >= 1000:
        return rf"{v:.0f}\%"
    return rf"{v:.2f}\%"


def _fmt_obj(v: float | None) -> str:
    if v is None or pd.isna(v):
        return "---"
    av = abs(v)
    if av >= 1e5:
        return f"{v:.4g}"
    if av >= 100:
        return f"{v:.2f}"
    return f"{v:.4f}"


# ---------------------------------------------------------------------------
# Core writer (generic over which metrics each solver contributes)
# ---------------------------------------------------------------------------

def _write_metric_tables(
    solver_frames: dict[str, pd.DataFrame],
    solver_metrics: dict[str, tuple[str, ...]],
    out_dir: Path,
    file_prefix: str,
    label_prefix: str,
    caption_builder,
    time_limit: float,
) -> None:
    families = sorted(
        {
            fam
            for df in solver_frames.values()
            if not df.empty
            for fam in df["problem_repo"].dropna().unique()
        }
    )
    if not families:
        return

    out_dir.mkdir(parents=True, exist_ok=True)

    for fam in families:
        per_solver: dict[str, pd.DataFrame] = {}
        for solver_name in solver_metrics:
            df = solver_frames.get(solver_name, pd.DataFrame())
            if df.empty:
                continue
            sub = df[df["problem_repo"] == fam]
            if sub.empty:
                continue
            per_solver[solver_name] = sub.set_index("instance")

        if not per_solver:
            continue

        solvers = list(per_solver.keys())
        all_instances = sorted(
            {inst for sub in per_solver.values() for inst in sub.index},
            key=lambda inst: instance_sort_key(fam, inst),
        )

        lead_align, lead_headers = lead_header(fam)
        n_lead = len(lead_headers)

        col_spec = "".join(lead_align)
        for s in solvers:
            col_spec += " | " + "r" * len(solver_metrics[s])

        top_cells = [""] * n_lead
        for s in solvers:
            top_cells.append(
                rf"\multicolumn{{{len(solver_metrics[s])}}}{{|c}}{{{latex_escape(solver_display(s))}}}"
            )
        header_top = " & ".join(top_cells) + r" \\"

        rule_pieces: list[str] = []
        col_start = n_lead + 1
        for s in solvers:
            width = len(solver_metrics[s])
            rule_pieces.append(rf"\cmidrule(lr){{{col_start}-{col_start + width - 1}}}")
            col_start += width
        cmidrules = " ".join(rule_pieces)

        bot_cells: list[str] = list(lead_headers)
        for s in solvers:
            bot_cells.extend(_METRIC_HEADERS[m] for m in solver_metrics[s])
        header_bot = " & ".join(bot_cells) + r" \\"

        n_values = [n_group_value(fam, inst) for inst in all_instances]
        use_n_midrules = (
            any(v is not None for v in n_values)
            and len(set(n_values)) < len(n_values)
        )

        body_lines: list[str] = []
        prev_n: int | None = None
        for idx, inst in enumerate(all_instances):
            full_cells: dict[str, dict[str, list]] = {}
            for s in solvers:
                sub = per_solver[s]
                if inst not in sub.index:
                    full_cells[s] = {
                        m: [None, "---", False]
                        for m in ("runtime", "tts", "gap", "obj")
                    }
                    continue
                row = sub.loc[inst]
                if isinstance(row, pd.DataFrame):
                    row = row.iloc[0]

                rt = as_float(row.get("wall_time_s"))
                raw_status = str(row.get("status", "")).upper()
                censored = False
                if rt is None and raw_status in ("TIMELIMIT", "TIME_LIMIT"):
                    rt = float(time_limit)
                    censored = True
                if raw_status == "KILLED":
                    effective_status = "KILLED"
                elif rt is not None and rt > time_limit:
                    effective_status = "TIMELIMIT"
                elif raw_status in ("TIMELIMIT", "TIME_LIMIT"):
                    effective_status = "TIMELIMIT"
                elif raw_status == "OPTIMAL":
                    effective_status = "OPTIMAL"
                else:
                    effective_status = raw_status or "UNKNOWN"

                tts = as_float(row.get("tts_s"))
                gap = row_gap_pct(row, s, effective_status)
                obj_val = as_float(row.get("incumbent"))
                obj_str = _fmt_obj(obj_val)
                if obj_val is not None and effective_status == "OPTIMAL":
                    obj_str = obj_str + _OPT_MARKER

                # The runtime column doubles as a gap column on timeout.
                if effective_status == "KILLED":
                    # External kill (OOM, walltime). Wall time is misleading
                    # (run aborted mid-search), so we show the relative gap
                    # the killed run had reached and tag it with a dagger; the
                    # caption explains the marker. TTS stays meaningful — it
                    # is the time at which the (now-best-known) incumbent was
                    # first found.
                    if gap is not None and not pd.isna(gap):
                        rt_value = gap
                        rt_str = _fmt_gap(gap) + r"$^{\dagger}$"
                        rt_kind = "gap"
                    else:
                        rt_value = None
                        rt_str = r"\textit{OOM}"
                        rt_kind = None
                elif effective_status == "TIMELIMIT":
                    if gap is not None and not pd.isna(gap):
                        rt_value = gap
                        rt_str = _fmt_gap(gap)
                        rt_kind = "gap"
                    else:
                        rt_value = rt
                        rt_str = (
                            rf"$>${_fmt_seconds(rt)}"
                            if censored and rt is not None
                            else _fmt_seconds(rt)
                        )
                        rt_kind = None
                else:
                    rt_value = rt
                    rt_str = _fmt_seconds(rt)
                    rt_kind = "runtime"
                full_cells[s] = {
                    "runtime": [rt_value, rt_str, rt_kind],
                    "tts":     [tts, _fmt_seconds(tts), True],
                    "gap":     [gap, _fmt_gap(gap), True],
                    "obj":     [obj_val, obj_str, True],
                }

            # Solvers that hold the row's best objective (within tolerance).
            obj_eligible = [
                (s, float(full_cells[s]["obj"][0]))
                for s in solvers
                if full_cells[s]["obj"][2]
                and full_cells[s]["obj"][0] is not None
                and not pd.isna(full_cells[s]["obj"][0])
            ]
            best_obj_solvers: set[str] = set()
            if obj_eligible:
                best_obj = min(v for _, v in obj_eligible)
                obj_tol = max(abs(best_obj) * _OBJ_RTOL, _OBJ_RTOL)
                best_obj_solvers = {
                    s for s, v in obj_eligible if abs(v - best_obj) <= obj_tol
                }

            for metric in ("runtime", "tts", "gap", "obj"):
                if metric == "runtime":
                    groups: dict[str, list[tuple[str, float]]] = {}
                    for s in solvers:
                        val, _str, kind = full_cells[s][metric]
                        if not kind or val is None or pd.isna(val):
                            continue
                        groups.setdefault(kind, []).append((s, float(val)))
                    bold_kinds = ["runtime"] if "runtime" in groups else ["gap"]
                    for kind in bold_kinds:
                        group = groups.get(kind, [])
                        if not group:
                            continue
                        best = min(v for _, v in group)
                        for s, v in group:
                            if v == best:
                                full_cells[s][metric][1] = (
                                    rf"\textbf{{{full_cells[s][metric][1]}}}"
                                )
                    continue

                eligible: list[tuple[str, float]] = []
                for s in solvers:
                    val, _str, ok = full_cells[s][metric]
                    if not ok or val is None or pd.isna(val):
                        continue
                    if metric == "tts" and best_obj_solvers and s not in best_obj_solvers:
                        continue
                    eligible.append((s, float(val)))
                if not eligible:
                    continue
                best = min(v for _, v in eligible)
                tol = (
                    max(abs(best) * _OBJ_RTOL, _OBJ_RTOL)
                    if metric == "obj"
                    else 0.0
                )
                for s, v in eligible:
                    is_best = abs(v - best) <= tol if tol else v == best
                    if is_best:
                        full_cells[s][metric][1] = (
                            rf"\textbf{{{full_cells[s][metric][1]}}}"
                        )

            line_cells = lead_cells(fam, inst)
            for s in solvers:
                line_cells.extend(full_cells[s][m][1] for m in solver_metrics[s])
            cur_n = n_values[idx]
            if use_n_midrules and idx > 0 and cur_n != prev_n:
                body_lines.append(r"\midrule")
            body_lines.append(" & ".join(line_cells) + r" \\")
            prev_n = cur_n

        body = "\n    ".join(body_lines)
        label = f"tab:{label_prefix}-{fam}"
        caption = caption_builder(fam)

        tex = (
            "% Auto-generated by misc/scripts/solver_results_summary.py — do not edit by hand.\n"
            "\\begin{table}[!ht]\n"
            "  \\centering\n"
            "  \\small\n"
            f"  \\caption{{{caption}}}\n"
            f"  \\label{{{label}}}\n"
            "  \\begin{adjustbox}{width=1.0\\textwidth,center=\\textwidth}\n"
            f"  \\begin{{tabular}}{{{col_spec}}}\n"
            "    \\toprule\n"
            f"    {header_top}\n"
            f"    {cmidrules}\n"
            f"    {header_bot}\n"
            "    \\midrule\n"
            f"    {body}\n"
            "    \\bottomrule\n"
            "  \\end{tabular}\n"
            "  \\end{adjustbox}\n"
            "\\end{table}\n"
        )

        out_path = out_dir / f"{file_prefix}_{fam}.tex"
        out_path.write_text(tex, encoding="utf-8")
        print(f"wrote {out_path}  [{len(all_instances)} instances × {len(solvers)} solvers]")


def write_latex_tables_per_family(
    solver_frames: dict[str, pd.DataFrame],
    out_dir: Path,
    time_limit: float,
) -> None:
    """Write runtime + objective LaTeX tables for every problem family."""
    families_have_data = any(not df.empty for df in solver_frames.values())
    if not families_have_data:
        print("No solver data — skipping LaTeX tables.")
        return

    def _family_label(fam: str) -> str:
        return FAMILY_LABEL.get(fam, rf"\texttt{{{latex_escape(fam)}}}")

    # ``$^{\dagger}$`` flags a run killed externally (OOM or SLURM walltime) —
    # the percentage shown is the gap at the moment of the kill, not at the
    # configured time limit. The optimality ``$^{\star}$`` marker is left
    # uncommented; its meaning is self-evident from context.
    _MARKER_NOTE = (
        r"\protect{\footnotesize $^{\dagger}$ killed externally "
        r"(OOM/walltime) — gap shown is the gap at termination, "
        r"not at the time limit.}"
    )

    def runtime_caption(fam: str) -> str:
        return rf"Per-instance results for {_family_label(fam)} instances. {_MARKER_NOTE}"

    def obj_caption(fam: str) -> str:
        return rf"Per-instance results for {_family_label(fam)} instances. {_MARKER_NOTE}"

    _write_metric_tables(
        solver_frames, _RUNTIME_METRICS, out_dir,
        file_prefix="runtime", label_prefix="runtime",
        caption_builder=runtime_caption, time_limit=time_limit,
    )
    _write_metric_tables(
        solver_frames, _RUNTIME_SPIN_METRICS, out_dir,
        file_prefix="runtime_spin", label_prefix="runtime-spin",
        caption_builder=runtime_caption, time_limit=time_limit,
    )
    _write_metric_tables(
        solver_frames, _OBJ_METRICS, out_dir,
        file_prefix="obj", label_prefix="obj",
        caption_builder=obj_caption, time_limit=time_limit,
    )
