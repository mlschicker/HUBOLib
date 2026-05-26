#!/usr/bin/env python3
"""
Exhaustive 2^n enumeration of a HUBO / HUSO instance.

For every assignment v in {0,1}^n (BIN) or {-1,+1}^n (SPIN) the script computes

    E(v) = offset + sum_T c_T prod_{i in T} v_i
    h_j(v) = sum_{T ∋ j} c_T prod_{i in T, i ≠ j} v_i       (partial derivative)

and from these extracts two populations:

  * GLOBAL OPTIMA  — assignments achieving min_v E(v).
  * 1-FLIP LOCAL OPTIMA — assignments v such that no single-coordinate flip
    decreases the energy. For BIN this is  (1 - 2 x_j) h_j(x) >= 0  for all j;
    for SPIN it is  -2 s_j h_j(s) >= 0  (equivalently s_j h_j <= 0). Both
    reduce to the same boolean check on the bitmask encoding below.

Each assignment is stored as a uint32 bitmask:
  * BIN  : bit i == x_i.
  * SPIN : bit i == 1 iff s_i == +1, 0 iff s_i == -1  (so s_i = 2 bit_i - 1).

Practical for n <= 30 (~10^9 states) on a workstation; memory peak ~few hundred MB.

Output: .npz with keys
    instance        — basename of the .hubo file (np.str_)
    var_type        — "BIN" or "SPIN"
    n               — number of variables (int)
    energy          — global optimum value (float)
    global_optima   — uint32[] bitmasks
    local_optima    — uint32[] bitmasks
    local_energies  — float64[] energies parallel to local_optima
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np
from tqdm import tqdm

THIS = Path(__file__).resolve()
sys.path.insert(0, str(THIS.parents[1] / "lib"))
from lp_utils import parse_hubo  # noqa: E402


def _bits_of(state_ids: np.ndarray, n: int) -> np.ndarray:
    """Unpack uint32 state ids into a (len, n) int8 matrix; bit i = x_i."""
    shifts = np.arange(n, dtype=np.uint32)
    return ((state_ids[:, None] >> shifts) & 1).astype(np.int8)


def _energies_for_states(state_ids: np.ndarray, inst, n: int) -> np.ndarray:
    """Direct energy evaluation at a (typically small) set of states.

    `bits` (0/1) is reinterpreted as ±1 spins when `inst.var_type == "SPIN"`.
    """
    bits = _bits_of(state_ids, n)
    vals = (2 * bits.astype(np.int8) - 1) if inst.var_type == "SPIN" else bits
    es = np.full(state_ids.size, inst.offset, dtype=np.float64)
    for idx, c in inst.terms:
        col = vals[:, idx[0]].astype(np.int64)
        for i in idx[1:]:
            col = col * vals[:, i]
        es += c * col
    return es


def enumerate_instance(hubo_path: Path, out_path: Path,
                       batch_log2: int = 20, tol: float = 1e-9) -> dict:
    inst = parse_hubo(str(hubo_path))
    if inst.var_type not in ("BIN", "SPIN"):
        raise ValueError(f"Unsupported VAR_TYPE={inst.var_type}")
    n = inst.n_vars
    if n > 30:
        raise ValueError(f"Exhaustive enumeration limited to n <= 30 (got n={n})")
    total = 1 << n
    batch_size = min(1 << batch_log2, total)
    n_batches = total // batch_size

    # Compile the polynomial into matrix form for the (very common) k<=2
    # terms — those collapse to a constant + linear vector + symmetric Q so
    # the per-batch energy is a single BLAS GEMM. Terms of degree >=3 fall
    # back to per-term prefix/suffix products.
    terms = [(np.asarray(idx, dtype=np.int64), float(c)) for idx, c in inst.terms]
    L_vec = np.zeros(n, dtype=np.float64)         # h_j contribution from k=1 terms
    Q_sym = np.zeros((n, n), dtype=np.float64)    # symmetric; off-diag has c, c
    k_high = []
    for idx, c in terms:
        if idx.size == 1:
            L_vec[int(idx[0])] += c
        elif idx.size == 2:
            i, j = int(idx[0]), int(idx[1])
            Q_sym[i, j] += c
            Q_sym[j, i] += c
        else:
            k_high.append((idx, c))

    best_energy = np.inf
    global_ids: list[np.ndarray] = []
    local_ids: list[np.ndarray] = []
    local_es: list[np.ndarray] = []

    t0 = time.time()
    pbar = tqdm(total=n_batches, desc=f"enum n={n}", unit="batch")
    for b in range(n_batches):
        lo = b * batch_size
        hi = lo + batch_size
        state_ids = np.arange(lo, hi, dtype=np.uint32)
        bits = _bits_of(state_ids, n)

        # Convert bits to the variable's native space (float64 for matrix mult).
        # SPIN: s_i = 2 x_i - 1 ∈ {-1, +1}; BIN: keep 0/1.
        if inst.var_type == "SPIN":
            vals_f = 2.0 * bits.astype(np.float64) - 1.0
            vals_i = 2 * bits - np.int8(1)        # int8 ±1 for the k>=3 path
        else:
            vals_f = bits.astype(np.float64)
            vals_i = bits

        # Quadratic+linear via a single GEMM (works for both BIN and SPIN —
        # only the value space of v_i differs):
        #   h_quad+lin = vals_f @ Q_sym + L_vec
        #   E_quad     = 0.5 * <vals_f, h_quad>     (Q_sym is symmetric, factor 2)
        #   E_lin      = vals_f @ L_vec
        h = vals_f @ Q_sym                                       # (batch, n)
        energy = (inst.offset
                  + 0.5 * np.einsum("ij,ij->i", vals_f, h)
                  + vals_f @ L_vec)
        h += L_vec                                               # add k=1 contributions

        # General k>=3 path
        for idx, c in k_high:
            k = idx.size
            cols = vals_i[:, idx]
            pref = np.empty((batch_size, k + 1), dtype=np.int8)
            suff = np.empty_like(pref)
            pref[:, 0] = 1
            for r in range(k):
                pref[:, r + 1] = pref[:, r] * cols[:, r]
            suff[:, k] = 1
            for r in range(k - 1, -1, -1):
                suff[:, r] = suff[:, r + 1] * cols[:, r]
            energy += c * pref[:, k].astype(np.float64)
            for r in range(k):
                h[:, int(idx[r])] += c * (pref[:, r] * suff[:, r + 1])

        # Global optima tracking
        batch_min = float(energy.min())
        if batch_min < best_energy - tol:
            best_energy = batch_min
            global_ids = []
        if batch_min <= best_energy + tol:
            gmask = energy <= best_energy + tol
            if gmask.any():
                global_ids.append(state_ids[gmask].copy())

        # 1-flip local optima.
        # BIN : ΔE_j = (1 - 2 x_j) h_j ; improving flip iff (1-2 x_j) h_j < 0.
        # SPIN: ΔE_j = -2 s_j h_j      ; improving flip iff s_j h_j > 0.
        # Under the bitmask convention (bit==1 iff v==+1 in SPIN, x==1 in BIN)
        # both reduce to the same boolean condition: bit==1 ∧ h>tol  OR
        # bit==0 ∧ h<-tol. (SPIN's factor 2 just rescales tol — irrelevant for
        # the strict-improvement test we want.)
        improving = np.where(bits.astype(bool), h > tol, h < -tol)
        lmask = ~improving.any(axis=1)
        if lmask.any():
            local_ids.append(state_ids[lmask].copy())
            local_es.append(energy[lmask].copy())

        pbar.update(1)
    pbar.close()

    if global_ids:
        g = np.concatenate(global_ids)
        # The accumulated globals may have been added when best_energy was
        # later tightened — re-filter against the final best.
        ge = _energies_for_states(g, inst, n)
        keep = ge <= best_energy + tol
        g = g[keep]
    else:
        g = np.array([], dtype=np.uint32)

    if local_ids:
        L = np.concatenate(local_ids)
        Le = np.concatenate(local_es)
    else:
        L = np.array([], dtype=np.uint32)
        Le = np.array([], dtype=np.float64)

    np.savez(
        str(out_path),
        instance=os.path.basename(str(hubo_path)),
        var_type=inst.var_type,
        n=n,
        energy=best_energy,
        global_optima=g.astype(np.uint32),
        local_optima=L.astype(np.uint32),
        local_energies=Le,
    )

    dt = time.time() - t0
    print(f"\nWrote {out_path}")
    print(f"  global optima : {g.size}  (E = {best_energy:.10g})")
    print(f"  local optima  : {L.size}")
    print(f"  total time    : {dt:.1f}s")
    return {"global": g, "local": L, "energy": best_energy}


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--hubo", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--batch-log2", type=int, default=20,
                    help="batch size = 2**this (default 20 ~= 1M states)")
    ap.add_argument("--tol", type=float, default=1e-9)
    args = ap.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    enumerate_instance(args.hubo, args.out,
                       batch_log2=args.batch_log2, tol=args.tol)


if __name__ == "__main__":
    main()
