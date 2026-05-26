#!/usr/bin/env python3
"""
HUBO -> SCIP directly via nonlinear (polynomial) constraint, spin-native.

Variant of scip_nl.py for SPIN inputs: instead of substituting
s_i = 2 x_i - 1 with x_i ∈ {0,1}, each spin variable is modeled as an
integer variable s_i ∈ [-1, 1] with the quadratic equality

    s_i^2 = 1

which forces s_i ∈ {-1, +1}. The HUBO polynomial is then passed verbatim
(in the original spin variables) to SCIP as

    z = H(s).

For BIN inputs the model is identical to scip_nl.py (binary x_i).

Usage:
  python scip_nl_spin.py <input.hubo> [--time-limit SEC] [--threads N]
                                       [--mip-gap GAP] [--log FILE]
                                       [--sol FILE] [--write MODEL]
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../lib"))
from lp_utils import parse_hubo

from pyscipopt import Model


def build_model(inst, name="hubo_nl_spin"):
    m = Model(name)

    if inst.var_type == "SPIN":
        s = [m.addVar(vtype="I", lb=-1, ub=1, name=f"s{i}")
             for i in range(inst.n_vars)]
        for i in range(inst.n_vars):
            m.addCons(s[i] * s[i] == 1, name=f"spin_{i}")
        var_expr = s
    else:
        x = [m.addVar(vtype="B", name=f"x{i}") for i in range(inst.n_vars)]
        var_expr = x

    # H(v) = offset + Σ_T c_T · Π_{i∈T} v_i,
    # where v_i = x_i (BIN) or v_i = s_i with s_i^2 = 1 (SPIN).
    poly = float(inst.offset)
    for idx, coeff in inst.terms:
        term = float(coeff)
        for i in idx:
            term = term * var_expr[i]
        poly = poly + term

    z = m.addVar(lb=-m.infinity(), ub=m.infinity(), name="z")
    m.addCons(z == poly, name="hubo_obj")
    m.setObjective(z, "minimize")
    return m


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("input", help="HUBO file")
    ap.add_argument("--time-limit", type=float, default=None)
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--mip-gap", type=float, default=None)
    ap.add_argument("--log", default=None, help="SCIP log file")
    ap.add_argument("--sol", default=None,
                    help="Write the best solution to this file (e.g. out.sol) after solving")
    ap.add_argument("--write", default=None,
                    help="Write the model (e.g. model.cip / model.lp / model.mps) before solving")
    args = ap.parse_args()

    inst = parse_hubo(args.input)
    max_deg = max((len(idx) for idx, _ in inst.terms), default=0)
    print(f"Parsed {args.input}: n={inst.n_vars}  terms={len(inst.terms)}  "
          f"max_deg={max_deg}  var_type={inst.var_type}  offset={inst.offset}")

    m = build_model(inst, name=os.path.splitext(os.path.basename(args.input))[0])

    if args.time_limit is not None:
        m.setParam("limits/time", args.time_limit)
    if args.threads is not None:
        m.setParam("parallel/maxnthreads", args.threads)
        m.setParam("lp/threads", args.threads)
    if args.mip_gap is not None:
        m.setParam("limits/gap", args.mip_gap)
    if args.log is not None:
        m.setLogfile(args.log)

    if args.write:
        m.writeProblem(args.write)
        print(f"Wrote model to {args.write}")

    m.optimize()

    print(f"Status:    {m.getStatus()}")
    if m.getNSols() > 0:
        print(f"Objective: {m.getObjVal():.8g}")
        print(f"Bound:     {m.getDualbound():.8g}")
        print(f"Gap:       {m.getGap():.6g}")
        if args.sol is not None:
            m.writeBestSol(args.sol)
            print(f"Wrote solution to {args.sol}")
    elif args.sol is not None:
        print(f"No feasible solution found; skipped writing {args.sol}")


if __name__ == "__main__":
    main()
