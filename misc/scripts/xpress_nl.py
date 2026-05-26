#!/usr/bin/env python3
"""
HUBO -> FICO Xpress directly via nonlinear (polynomial) expression.

Reads a HUBO file (BIN or SPIN) and hands the HUBO polynomial to Xpress as a
single general nonlinear constraint

    z = H(x)

then minimizes z.  No linearization, parity reformulation, or quadratization
is performed: Xpress sees the polynomial exactly as written in the HUBO file
(modulo the substitution s_i = 2 x_i - 1 for SPIN inputs, which is needed
because Xpress has no native {-1,+1} variable type).  Intended as the fairest
direct-Xpress counterpart to gurobi_nl.py.

Requires the FICO Xpress Python API (`pip install xpress`).

Usage:
  python xpress_nl.py <input.hubo> [--time-limit SEC] [--threads N]
                                    [--mip-gap GAP] [--log FILE]
                                    [--sol FILE] [--write MODEL]
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../lib"))
from lp_utils import parse_hubo

import xpress as xp

# Sanity-print which Python and which xpress library got loaded.  On this
# cluster `~/.bashrc` exports a global LD_LIBRARY_PATH pointing at a system
# Xpress install which can shadow the wheel's bundled libxprs.so and yield
# confusing license errors (e.g. "license only authorizes up to release 9.8"
# when xpress.__version__ is itself 9.8).  Printing the path makes it
# obvious which copy is actually loaded.
print(f"[xpress_nl] python  = {sys.executable}")
print(f"[xpress_nl] xpress  = {xp.__version__}  ({xp.__file__})")


def build_model(inst, name="hubo_nl"):
    m = xp.problem(name=name)
    x = [m.addVariable(name=f"x{i}", vartype=xp.binary) for i in range(inst.n_vars)]

    if inst.var_type == "SPIN":
        var_expr = [2 * x[i] - 1 for i in range(inst.n_vars)]
    else:
        var_expr = x

    # H(x) = offset + Σ_T c_T · Π_{i∈T} v_i,
    # where v_i = x_i (BIN) or v_i = 2 x_i - 1 (SPIN).
    poly = float(inst.offset)
    for idx, coeff in inst.terms:
        term = float(coeff)
        for i in idx:
            term = term * var_expr[i]
        poly = poly + term

    z = m.addVariable(name="z", lb=-xp.infinity, ub=xp.infinity)
    m.addConstraint(z == poly)
    m.setObjective(z, sense=xp.minimize)
    return m, x, z


def write_gurobi_style_sol(path, name, obj_val, x_vars, x_values):
    """Write a solution file in the Gurobi `.sol` format so downstream
    tooling that already consumes Gurobi solutions can read Xpress runs."""
    with open(path, "w") as f:
        f.write(f"# Solution for model {name}\n")
        f.write(f"# Objective value = {obj_val:.16e}\n")
        for v, val in zip(x_vars, x_values):
            # Match Gurobi's `x[i] <val>` convention used by gurobi_nl.py.
            # Xpress names variables `x0`, `x1`, ... — rewrite to `x[i]`.
            name_i = v.name
            if name_i.startswith("x") and name_i[1:].isdigit():
                name_i = f"x[{name_i[1:]}]"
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
    m, x, z = build_model(inst, name=name)

    if args.log is not None:
        m.setLogFile(args.log)

    if args.time_limit is not None:
        # Xpress 9.x: `timelimit` is the modern (double) hard wall-clock limit.
        m.controls.timelimit = args.time_limit
    if args.threads is not None:
        m.controls.threads = args.threads
    if args.mip_gap is not None:
        m.controls.miprelstop = args.mip_gap

    if args.write:
        # write() infers the format from the extension (.lp, .mps, ...).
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
        # Relative MIP gap, matching Gurobi's convention |obj - bound| / max(|obj|, 1e-10).
        gap = abs(obj - bound) / max(abs(obj), 1e-10)
        print(f"Objective: {obj:.8g}")
        print(f"Bound:     {bound:.8g}")
        print(f"Gap:       {gap:.6g}")
        if args.sol is not None:
            x_values = m.getSolution(x)
            write_gurobi_style_sol(args.sol, name, obj, x, x_values)
            print(f"Wrote solution to {args.sol}")
    elif args.sol is not None:
        print(f"No feasible solution found; skipped writing {args.sol}")


if __name__ == "__main__":
    main()
