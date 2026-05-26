#!/usr/bin/env python3
"""
HUBO -> FICO Xpress directly via nonlinear (polynomial) expression, spin-native.

Variant of xpress_nl.py for SPIN inputs: instead of substituting
s_i = 2 x_i - 1 with x_i ∈ {0,1}, each spin variable is modeled as an
integer variable s_i ∈ [-1, 1] with the quadratic equality

    s_i^2 = 1

which forces s_i ∈ {-1, +1}. The HUBO polynomial is then passed verbatim
(in the original spin variables) to Xpress as

    z = H(s)

For BIN inputs the model is identical to xpress_nl.py (binary x_i).

Xpress detects the non-convex quadratic equalities on its own and engages
the global MINLP solver automatically (no analog of Gurobi's `NonConvex=2`
parameter is required).

Requires the FICO Xpress Python API (`pip install xpress`).

Usage:
  python xpress_nl_spin.py <input.hubo> [--time-limit SEC] [--threads N]
                                         [--mip-gap GAP] [--log FILE]
                                         [--sol FILE] [--write MODEL]
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../lib"))
from lp_utils import parse_hubo

import xpress as xp

# Sanity-print which Python and which xpress library got loaded.  See the
# matching note in xpress_nl.py for why this is helpful on the cluster.
print(f"[xpress_nl_spin] python  = {sys.executable}")
print(f"[xpress_nl_spin] xpress  = {xp.__version__}  ({xp.__file__})")


def build_model(inst, name="hubo_nl_spin"):
    m = xp.problem(name=name)

    if inst.var_type == "SPIN":
        s = [m.addVariable(name=f"s{i}", vartype=xp.integer, lb=-1, ub=1)
             for i in range(inst.n_vars)]
        for i in range(inst.n_vars):
            m.addConstraint(s[i] * s[i] == 1)
        var_expr = s
        out_vars = s
    else:
        x = [m.addVariable(name=f"x{i}", vartype=xp.binary)
             for i in range(inst.n_vars)]
        var_expr = x
        out_vars = x

    # H(v) = offset + Σ_T c_T · Π_{i∈T} v_i,
    # where v_i = x_i (BIN) or v_i = s_i with s_i^2 = 1 (SPIN).
    poly = float(inst.offset)
    for idx, coeff in inst.terms:
        term = float(coeff)
        for i in idx:
            term = term * var_expr[i]
        poly = poly + term

    z = m.addVariable(name="z", lb=-xp.infinity, ub=xp.infinity)
    m.addConstraint(z == poly)
    m.setObjective(z, sense=xp.minimize)
    return m, out_vars, z


def write_gurobi_style_sol(path, name, obj_val, vars_, values, var_type):
    """Write a solution file in the Gurobi `.sol` format so downstream
    tooling that already consumes Gurobi solutions can read Xpress runs."""
    prefix = "s" if var_type == "SPIN" else "x"
    with open(path, "w") as f:
        f.write(f"# Solution for model {name}\n")
        f.write(f"# Objective value = {obj_val:.16e}\n")
        for v, val in zip(vars_, values):
            name_i = v.name
            if name_i.startswith(prefix) and name_i[len(prefix):].isdigit():
                name_i = f"{prefix}[{name_i[len(prefix):]}]"
            f.write(f"{name_i} {int(round(val))}\n")


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("input", help="HUBO file")
    ap.add_argument("--time-limit", type=float, default=None)
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--mip-gap", type=float, default=None)
    ap.add_argument("--log", default=None, help="Xpress log file")
    ap.add_argument("--sol", default=None,
                    help="Write the best solution to this file (e.g. out.sol) after solving")
    ap.add_argument("--write", default=None,
                    help="Write the model (e.g. model.lp / model.mps) before solving")
    args = ap.parse_args()

    inst = parse_hubo(args.input)
    max_deg = max((len(idx) for idx, _ in inst.terms), default=0)
    print(f"Parsed {args.input}: n={inst.n_vars}  terms={len(inst.terms)}  "
          f"max_deg={max_deg}  var_type={inst.var_type}  offset={inst.offset}")

    name = os.path.splitext(os.path.basename(args.input))[0]
    m, vars_, z = build_model(inst, name=name)

    if args.log is not None:
        m.setLogFile(args.log)

    if args.time_limit is not None:
        m.controls.timelimit = args.time_limit
    if args.threads is not None:
        m.controls.threads = args.threads
    if args.mip_gap is not None:
        m.controls.miprelstop = args.mip_gap

    if args.write:
        root, ext = os.path.splitext(args.write)
        flags = ext.lstrip(".") if ext else ""
        m.write(root, flags)
        print(f"Wrote model to {args.write}")

    m.optimize()

    solve_status = m.attributes.solvestatus
    sol_status = m.attributes.solstatus
    print(f"SolveStatus: {solve_status}  SolStatus: {sol_status}")

    has_sol = sol_status in (xp.SolStatus.OPTIMAL, xp.SolStatus.FEASIBLE)
    if has_sol:
        obj = m.attributes.objval
        bound = m.attributes.bestbound
        gap = abs(obj - bound) / max(abs(obj), 1e-10)
        print(f"Objective: {obj:.8g}")
        print(f"Bound:     {bound:.8g}")
        print(f"Gap:       {gap:.6g}")
        if args.sol is not None:
            values = m.getSolution(vars_)
            write_gurobi_style_sol(args.sol, name, obj, vars_, values, inst.var_type)
            print(f"Wrote solution to {args.sol}")
    elif args.sol is not None:
        print(f"No feasible solution found; skipped writing {args.sol}")


if __name__ == "__main__":
    main()
