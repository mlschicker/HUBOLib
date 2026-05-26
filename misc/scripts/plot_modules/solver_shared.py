"""Constants and small helpers shared across the solver-results plotting and
LaTeX-table modules. Imported by:

- :mod:`plot_modules.solver_logs` — log collection
- :mod:`plot_modules.solver_runtime_plots` — runtime + gap scatter plots
- :mod:`plot_modules.solver_cactus_plots` — cactus plots
- :mod:`plot_modules.solver_bounds_plots` — bound-evolution plots
- :mod:`plot_modules.solver_tables` — LaTeX per-family tables
- :mod:`solver_results_summary` — CLI driver

Anything used by exactly one module stays in that module; anything used by
two or more lives here.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------------------------
# Solver identity, palette, ordering
# ---------------------------------------------------------------------------

SOLVER_ORDER: tuple[str, ...] = ("HUES", "HUES-SG", "QBPP", "SCIP", "Gurobi", "Xpress")

# Display name overrides for plot legends and LaTeX table headers. The
# internal key (e.g. "QBPP") stays as-is in CSV columns, file paths, log
# directories, and code identifiers; only the rendered label changes.
SOLVER_DISPLAY: dict[str, str] = {
    "QBPP": "QUBO++",
}


def solver_display(name: str) -> str:
    """Return the display label for ``name`` (falls back to ``name``)."""
    return SOLVER_DISPLAY.get(name, name)

# Per-solver color used across cactus, scatter, and bound-evolution plots so
# the same solver looks the same in every figure. ``-spin`` variants reuse
# their base color and are differentiated by line style instead.
SOLVER_COLORS: dict[str, str] = {
    "HUES":        "#2ca02c",
    "HUES-SG":     "#2ca02c",
    "QBPP":        "#9467bd",
    "SCIP":        "#1f77b4",
    "SCIP-spin":   "#1f77b4",
    "Gurobi":      "#d62728",
    "Gurobi-spin": "#d62728",
    "Xpress":      "#ff7f0e",
    "Xpress-spin": "#ff7f0e",
}

# Solvers drawn with a non-solid line in cactus / bound plots. ``-spin`` variants
# get dashed; ``HUES-SG`` (subgradient bound) gets dotted to stay distinguishable
# from regular HUES while sharing its color.
SOLVER_LINESTYLES: dict[str, str] = {
    "Gurobi-spin": "--",
    "SCIP-spin":   "--",
    "Xpress-spin": "--",
    "HUES-SG":     ":",
}


# ---------------------------------------------------------------------------
# Marker helpers
# ---------------------------------------------------------------------------

def degree_marker(deg: int) -> tuple[int, int, int]:
    """Regular-polygon marker for an instance's max term degree: deg 3 →
    triangle, deg 4 → square, deg 5 → pentagon, …
    """
    sides = max(int(deg), 3)
    # matplotlib marker spec: (numsides, style=0 (polygon), angle).
    # Rotate the triangle so it points up; rotate the square so a flat edge
    # sits on the bottom rather than rotated 45 degrees.
    angle = 0 if sides != 4 else 45
    return (sides, 0, angle)


# ---------------------------------------------------------------------------
# Status / numeric helpers
# ---------------------------------------------------------------------------

def solved_mask(df: pd.DataFrame) -> pd.Series:
    """``True`` for rows considered solved-to-optimality."""
    return df["status"].astype(str).str.upper().eq("OPTIMAL")


def as_float(v) -> float | None:
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if pd.isna(f):
        return None
    return f


def row_gap_pct(row: pd.Series, solver: str, effective_status: str) -> float | None:
    """Best-known gap in percent for ``row``, recomputed from the reported
    incumbent and best_bound rather than relying on the solver's own field.

    SCIP and Gurobi each define ``mip_gap`` slightly differently (SCIP reports
    it as ``infinite`` whenever primal and dual have opposite signs, even when
    the standard ``|inc-bb|/|inc|`` is a perfectly finite huge percentage),
    and we'd rather have one consistent definition across solvers. Returns:

    - ``0.0`` if the run is marked optimal or both bounds are effectively zero.
    - ``None`` when the relative gap is mathematically meaningless (incumbent
      at zero without a matching zero bound, or one of the bounds missing).
    - ``float("inf")`` for arithmetic infinity (extremely rare here once the
      ``abs(inc) < 1e-9`` guard rules out divide-by-near-zero).
    - the standard percentage otherwise.

    The ``solver`` argument is kept for callsite symmetry but is no longer
    consulted.
    """
    del solver  # gap is now solver-agnostic by design

    if effective_status == "OPTIMAL":
        return 0.0

    inc_raw = row.get("incumbent")
    bb_raw = row.get("best_bound")
    inc = float(inc_raw) if inc_raw is not None and not pd.isna(inc_raw) else None
    bb = float(bb_raw) if bb_raw is not None and not pd.isna(bb_raw) else None

    # |incumbent| ≈ 0 ⇒ relative gap is undefined. If best_bound is also zero
    # the solver effectively proved optimality (just didn't mark the run as
    # OPTIMAL); otherwise the gap is meaningless and we report "---".
    if inc is not None and abs(inc) < 1e-9:
        if bb is not None and abs(bb) < 1e-9:
            return 0.0
        return None

    if inc is None or bb is None:
        return None
    denom = abs(inc)
    if denom < 1e-12:
        return None

    gap = abs(inc - bb) / denom * 100.0
    if gap == float("inf"):
        return float("inf")
    return gap


# ---------------------------------------------------------------------------
# Per-family labels and instance-name parsers (LaTeX-friendly)
# ---------------------------------------------------------------------------

FAMILY_LABEL: dict[str, str] = {
    "01-p-spin":                r"$p$-spin spin glass",
    "02-labs-golay":            r"LABS and Golay sequence",
    "03-max-xor-sat":           r"MAX-XOR-$k$-SAT",
    "04-mixed-spin-cauchy":     r"mixed-degree spin glass with Cauchy couplings",
    "05-sourlas-codes":         r"Sourlas code",
    "06-costas-arrays":         r"Costas array",
    "07-densest-subhypergraph": r"densest subhypergraph",
    "08-cover-problems":        r"hitting set",
    "09-random-hubo":           r"random degree-$k$ HUBO",
}

# Per-family parser: regex over the instance basename + LaTeX column headers
# for each captured parameter. Group ordering matches header ordering. The
# first captured group doubles as the midrule grouping key (typically $n$).
FAMILY_PARSERS: dict[str, tuple[re.Pattern[str], tuple[str, ...]]] = {
    "01-p-spin": (
        re.compile(r"^pspin_n(\d+)_p(\d+)_m(\d+)_s(\d+)$"),
        ("$n$", "$p$", "$m$", "$s$"),
    ),
    "02-labs-golay": (
        re.compile(r"^(golay|labs)_L(\d+)$"),
        ("Type", "$L$"),
    ),
    "03-max-xor-sat": (
        re.compile(r"^max_xor_n(\d+)_m(\d+)_k(\d+)_s(\d+)$"),
        ("$n$", "$m$", "$k$", "$s$"),
    ),
    "04-mixed-spin-cauchy": (
        re.compile(r"^cauchy_spin_n(\d+)_m(\d+)_k(\d+-\d+)_s(\d+)$"),
        ("$n$", "$m$", "$k$", "$s$"),
    ),
    "05-sourlas-codes": (
        re.compile(r"^sourlas_n(\d+)_m(\d+)_k(\d+)_p(\d+)_s(\d+)$"),
        ("$n$", "$m$", "$k$", "$p$", "$s$"),
    ),
    "06-costas-arrays": (
        re.compile(r"^costas_n(\d+)$"),
        ("$n$",),
    ),
    "07-densest-subhypergraph": (
        re.compile(r"^densest_n(\d+)_m(\d+)_k(\d+)_t(\d+)$"),
        ("$n$", "$m$", "$k$", "$t$"),
    ),
    "08-cover-problems": (
        re.compile(r"^private_exact_(\d+)$"),
        ("ID",),
    ),
    "09-random-hubo": (
        re.compile(r"^random_hubo_n(\d+)_m(\d+)_k(\d+)_s(\d+)$"),
        ("$n$", "$m$", "$k$", "$s$"),
    ),
}


def latex_escape(s: str) -> str:
    return (
        str(s)
        .replace("\\", r"\textbackslash{}")
        .replace("&", r"\&")
        .replace("%", r"\%")
        .replace("$", r"\$")
        .replace("#", r"\#")
        .replace("_", r"\_")
        .replace("{", r"\{")
        .replace("}", r"\}")
    )


def lead_header(fam: str) -> tuple[list[str], list[str]]:
    """``(column_alignments, header_labels)`` for the leading instance
    columns. Falls back to a single ``Instance`` column when the family has
    no registered parser."""
    parser = FAMILY_PARSERS.get(fam)
    if parser is not None:
        headers = list(parser[1])
        return (["c"] * len(headers), headers)
    return (["l"], ["Instance"])


def lead_cells(fam: str, instance: str) -> list[str]:
    parser = FAMILY_PARSERS.get(fam)
    if parser is not None:
        m = parser[0].match(instance)
        if m:
            return [
                str(int(g)) if g.isdigit() else latex_escape(g) for g in m.groups()
            ]
    return [latex_escape(instance)]


def instance_sort_key(fam: str, instance: str):
    """Stable sort key — numeric when the family has a parser so n025 < n100."""
    parser = FAMILY_PARSERS.get(fam)
    if parser is not None:
        m = parser[0].match(instance)
        if m:
            return tuple(int(g) if g.isdigit() else g for g in m.groups())
    return (instance,)


def n_group_value(fam: str, instance: str):
    """Group key used to insert midrules between blocks sharing the same
    grouping parameter (typically ``$n$``)."""
    parser = FAMILY_PARSERS.get(fam)
    if parser is not None:
        m = parser[0].match(instance)
        if m:
            g = m.group(1)
            return int(g) if g.isdigit() else g
    return None


# ---------------------------------------------------------------------------
# Instance-metrics loader (used by every plot that wants n_vars / max_degree)
# ---------------------------------------------------------------------------

def load_instance_metrics(metrics_csv: Path) -> pd.DataFrame:
    """Return a ``(instance, problem_repo) -> (n_vars_hubo, max_degree)`` frame."""
    if not metrics_csv.exists():
        print(f"instance metrics CSV not found at {metrics_csv} — degree info will be missing.")
        return pd.DataFrame(columns=["instance", "problem_repo", "max_degree", "n_vars_hubo"])

    df = pd.read_csv(metrics_csv)
    df = df[["instance", "problem_repo", "n_vars", "max_degree"]].copy()
    # instance_metrics.csv keeps the .hubo suffix; qbpp logs do not.
    df["instance"] = df["instance"].str.removesuffix(".hubo")
    df = df.rename(columns={"n_vars": "n_vars_hubo"})
    return df


# ---------------------------------------------------------------------------
# matplotlib style hook
# ---------------------------------------------------------------------------

def install_tex_style() -> None:
    """Apply the repo's standard plot style. Thin wrapper so callers don't
    have to repeat the sys.path dance to find the existing
    ``plot_modules.common.set_tex_style`` helper."""
    here = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(here))
    from plot_modules.common import set_tex_style
    set_tex_style()
