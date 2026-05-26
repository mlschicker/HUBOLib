#!/usr/bin/env python3
"""
HUBO -> Gurobi directly via nonlinear (polynomial) constraint.

Reads a HUBO file (BIN or SPIN) and hands the HUBO polynomial to Gurobi as a
single general nonlinear constraint

    z = H(x)   (addGenConstrNL)

then minimizes z.  No linearization, parity reformulation, or quadratization
is performed: Gurobi sees the polynomial exactly as written in the HUBO file
(modulo the substitution s_i = 2 x_i - 1 for SPIN inputs, which is needed
because Gurobi has no native {-1,+1} variable type).

Requires gurobipy >= 12 (general nonlinear constraints support polynomials
of arbitrary degree).

Usage:
  python gurobi_nl.py <input.hubo> [--time-limit SEC] [--threads N]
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


def build_model(inst, name="hubo_nl"):
    m = gp.Model(name)
    x = m.addVars(inst.n_vars, vtype=GRB.BINARY, name="x")

    if inst.var_type == "SPIN":
        var_expr = [2 * x[i] - 1 for i in range(inst.n_vars)]
    else:
        var_expr = [x[i] for i in range(inst.n_vars)]

    # H(x) = offset + Σ_T c_T · Π_{i∈T} v_i,
    # where v_i = x_i (BIN) or v_i = 2 x_i - 1 (SPIN).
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
