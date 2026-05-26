from __future__ import annotations

import os
import shutil
from pathlib import Path

import matplotlib as mpl
import numpy as np
import seaborn as sns

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[3]
METRICS_CSV = REPO_ROOT / "misc/metrics/instance_metrics.csv"
BENCHMARK_CSV = REPO_ROOT / "misc/metrics/benchmark_results.csv"
GUROBI_LOG = REPO_ROOT / "misc/scripts/gurobi.log"
OUT_DIR = REPO_ROOT / "misc/plots"

# ---------------------------------------------------------------------------
# Style
# ---------------------------------------------------------------------------

sns.set_theme(style="whitegrid", palette="tab10", font_scale=1.05)


def set_tex_style() -> None:
    """Apply a TeX-like style to all matplotlib plots.

    Default: use matplotlib's mathtext with Computer Modern (TeX-like, robust).
    Optional: enable full LaTeX rendering by setting env var HUBOLIB_USETEX=1
    (requires a working LaTeX toolchain).
    """

    want_tex = os.environ.get("HUBOLIB_USETEX", "0") not in ("0", "false", "False", "")
    use_tex = bool(want_tex and (shutil.which("latex") is not None))

    mpl.rcParams.update(
        {
            "figure.dpi": 150,
            "savefig.bbox": "tight",
            "text.usetex": use_tex,
            "mathtext.fontset": "cm",
            "font.family": "serif",
            "font.serif": [
                "Computer Modern Roman",
                "CMU Serif",
                "DejaVu Serif",
            ],
            "axes.unicode_minus": False,
            "axes.formatter.use_mathtext": True,
        }
    )

    if use_tex:
        mpl.rcParams.update(
            {
                "text.latex.preamble": r"\\usepackage{amsmath}\\usepackage{amssymb}",
            }
        )


# Apply on import so every plot module gets consistent styling.
set_tex_style()

# ---------------------------------------------------------------------------
# Colors
# ---------------------------------------------------------------------------

# Stable colour map: assign one colour per family in sorted order.
_PALETTE = sns.color_palette("tab10", n_colors=12)


def family_palette(families: list[str]) -> dict[str, tuple]:
    return {f: _PALETTE[i % len(_PALETTE)] for i, f in enumerate(sorted(set(families)))}


def ensure_out_dir() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)


def safe_log_clip(arr: np.ndarray | float, eps: float = 1e-12):
    """Clip values for log-scale plotting."""
    if isinstance(arr, (float, int)):
        return max(float(arr), eps)
    return np.asarray(arr).clip(min=eps)
