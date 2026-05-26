#!/usr/bin/env python3
"""
HUBO -> Gurobi directly via nonlinear (polynomial) constraint, spin-native.

Variant of gurobi_nl.py for SPIN inputs: instead of substituting
s_i = 2 x_i - 1 with x_i ∈ {0,1}, each spin variable is modeled as an
integer variable s_i ∈ [-1, 1] with the quadratic equality

    s_i^2 = 1

which forces s_i ∈ {-1, +1}. The HUBO polynomial is then passed verbatim
(in the original spin variables) to Gurobi as

    z = H(s)   (addGenConstrNL).

For BIN inputs the model is identical to gurobi_nl.py (binary x_i).

Requires gurobipy >= 12.

Usage:
  python gurobi_nl_spin.py <input.hubo> [--time-limit SEC] [--threads N]
                                         [--mip-gap GAP] [--log FILE]
                                         [--sol FILE] [--write MODEL]
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../lib"))
from lp_utils import parse_hubo

import gurobipy as gp
from gurobipy import GRB


def build_model(inst, name="hubo_nl_spin"):
    m = gp.Model(name)

    if inst.var_type == "SPIN":
        s = m.addVars(inst.n_vars, vtype=GRB.INTEGER, lb=-1, ub=1, name="s")
        for i in range(inst.n_vars):
            m.addQConstr(s[i] * s[i] == 1, name=f"spin_{i}")
        var_expr = [s[i] for i in range(inst.n_vars)]
    else:
        x = m.addVars(inst.n_vars, vtype=GRB.BINARY, name="x")
        var_expr = [x[i] for i in range(inst.n_vars)]

    # H(v) = offset + Σ_T c_T · Π_{i∈T} v_i,
    # where v_i = x_i (BIN) or v_i = s_i with s_i^2 = 1 (SPIN).
    poly = float(inst.offset)
    for idx, coeff in inst.terms:
        term = float(coeff)
        for i in idx:
            term = term * var_expr[i]
        poly = poly + term

    z = m.addVar(lb=-GRB.INFINITY, ub=GRB.INFINITY, name="z")
    m.addGenConstrNL(z, poly, name="hubo_obj")
    m.setObjective(z, GRB.MINIMIZE)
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
    ap.add_argument("--log", default=None, help="Gurobi log file")
    ap.add_argument("--sol", default=None,
                    help="Write the best solution to this file (e.g. out.sol) after solving")
    ap.add_argument("--write", default=None,
                    help="Write the model (e.g. model.lp / model.mps) before solving")
    args = ap.parse_args()

    inst = parse_hubo(args.input)
    max_deg = max((len(idx) for idx, _ in inst.terms), default=0)
    print(f"Parsed {args.input}: n={inst.n_vars}  terms={len(inst.terms)}  "
          f"max_deg={max_deg}  var_type={inst.var_type}  offset={inst.offset}")

    m = build_model(inst, name=os.path.splitext(os.path.basename(args.input))[0])

    # s_i^2 = 1 is a non-convex quadratic equality; enable spatial branching.
    if inst.var_type == "SPIN":
        m.Params.NonConvex = 2

    if args.time_limit is not None:
        m.Params.TimeLimit = args.time_limit
    if args.threads is not None:
        m.Params.Threads = args.threads
    if args.mip_gap is not None:
        m.Params.MIPGap = args.mip_gap
    if args.log is not None:
        m.Params.LogFile = args.log

    if args.write:
        m.write(args.write)
        print(f"Wrote model to {args.write}")

    m.optimize()

    print(f"Status:    {m.Status}")
    if m.SolCount > 0:
        print(f"Objective: {m.ObjVal:.8g}")
        print(f"Bound:     {m.ObjBound:.8g}")
        print(f"Gap:       {m.MIPGap:.6g}")
        if args.sol is not None:
            m.write(args.sol)
            print(f"Wrote solution to {args.sol}")
    elif args.sol is not None:
        print(f"No feasible solution found; skipped writing {args.sol}")


if __name__ == "__main__":
    main()
