#!/usr/bin/env python3
"""
Plot the "distribution of 1s" (BIN) / "average spin" (SPIN) in a population
of HUBO/HUSO solutions enumerated by :mod:`enumerate_solutions`.

Produces a single PNG / PDF with two heatmap panels — one for the global
optima and one for the 1-flip local optima — showing the pairwise Pearson
correlation matrix

    C_ij = ( E[v_i v_j] - E[v_i] E[v_j] ) / sqrt( var(v_i) var(v_j) )

over the bit encoding of each population (Pearson on bits and on spins are
equal — they differ only by an affine reparametrisation).

Diagonal cells overlay the per-variable marginal:
    BIN  : P(x_i = 1)     in [0, 1]
    SPIN : <s_i>          in [-1, +1]

A degenerate population (single assignment, all variances zero) is shown
as a zero matrix; the marginals on the diagonal still convey the (unique)
assignment in that case.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def _unpack(state_ids: np.ndarray, n: int) -> np.ndarray:
    """uint32 bitmasks -> (len, n) int8 bit matrix; bit i of id is column i."""
    shifts = np.arange(n, dtype=np.uint32)
    return ((state_ids[:, None] >> shifts) & 1).astype(np.int8)


def _correlation(bits: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return (marginals P(x_i=1) of shape (n,), Pearson correlation (n,n))."""
    N, n = bits.shape
    if N == 0:
        nan = np.full(n, np.nan)
        return nan, np.full((n, n), np.nan)
    x = bits.astype(np.float64)
    mu = x.mean(axis=0)
    centered = x - mu
    cov = centered.T @ centered / N
    std = np.sqrt(np.clip(np.diag(cov), 0, None))
    denom = np.outer(std, std)
    with np.errstate(invalid="ignore", divide="ignore"):
        corr = np.where(denom > 0, cov / denom, 0.0)
    # diagonal becomes 1 where var>0, 0 (by the where above) where var==0.
    return mu, corr


def _draw_panel(ax, corr, mu, title, var_type):
    n = corr.shape[0]
    im = ax.imshow(corr, cmap="RdBu_r", vmin=-1.0, vmax=1.0,
                   interpolation="nearest", aspect="equal")
    ax.set_title(title, fontsize=11)
    ax.set_xlabel("variable index")
    ax.set_ylabel("variable index")
    ticks = np.arange(0, n, 5)
    ax.set_xticks(ticks)
    ax.set_yticks(ticks)
    # mu is P(bit=1); convert to ⟨s_i⟩ for SPIN display.
    mu_disp = (2.0 * mu - 1.0) if var_type == "SPIN" else mu
    for i in range(n):
        ax.text(i, i, f"{mu_disp[i]:+.2f}" if np.isfinite(mu_disp[i]) else "–",
                ha="center", va="center", fontsize=5,
                color="black",
                bbox=dict(facecolor="white", alpha=0.7,
                          edgecolor="none", pad=0.5))
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, type=Path,
                    help=".npz produced by enumerate_solutions.py")
    ap.add_argument("--out", required=True, type=Path,
                    help="output figure path (.png or .pdf)")
    args = ap.parse_args()

    d = np.load(str(args.input), allow_pickle=True)
    n = int(d["n"])
    inst = str(d["instance"])
    energy = float(d["energy"])
    var_type = str(d["var_type"]) if "var_type" in d.files else "BIN"
    g_ids = d["global_optima"]
    l_ids = d["local_optima"]
    l_es = d["local_energies"]

    g_bits = _unpack(g_ids, n)
    l_bits = _unpack(l_ids, n)
    g_mu, g_corr = _correlation(g_bits)
    l_mu, l_corr = _correlation(l_bits)

    fig, axes = plt.subplots(1, 2, figsize=(13, 6.2),
                             constrained_layout=True)
    headline = ("Average spin ⟨s_i⟩"
                if var_type == "SPIN" else "Fraction of 1s P(x_i=1)")

    im0 = _draw_panel(
        axes[0], g_corr, g_mu,
        f"Global optima  (count = {g_ids.size})"
        + ("  [single assignment]" if g_ids.size == 1 else ""),
        var_type,
    )
    if l_es.size:
        e_min = float(np.min(l_es))
        e_max = float(np.max(l_es))
        sub = f"  E ∈ [{e_min:.4g}, {e_max:.4g}]"
    else:
        sub = ""
    im1 = _draw_panel(
        axes[1], l_corr, l_mu,
        f"1-flip local optima  (count = {l_ids.size}){sub}",
        var_type,
    )

    cbar = fig.colorbar(
        im1, ax=axes, shrink=0.85, location="right",
        label=f"Pearson correlation (diag cells: {headline})",
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=180)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
