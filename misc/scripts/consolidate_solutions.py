#!/usr/bin/env python3
"""
Consolidate per-solver .sol files into a single best-known solution per
instance, written to <problem_dir>/solution/ in the HUBOLib canonical format.

For each problem directory (`<repo>/[0-9]*-*`):

  1. Walk all `.hubo` files, deduped by basename. When the same instance
     appears under both `instances/` and `models/<encoding>/instances/`,
     the `models/`-rooted copy is preferred (it is the canonical model).

  2. For each instance, look up every solver's `results/<solver>/solutions/
     <instance>.sol` and parse + evaluate it.

  3. Pick the best candidate:
        sort by (energy, not optimal, solver_priority)
     where solver_priority = [gurobi, scip, hues, qbpp].

  4. Write `<instance>.opt.sol` if any solver claims optimality at the best
     energy (cross-checked within --tol), else `<instance>.bst.sol`.

  5. Emit `README.md` in the solution/ folder with one row per instance.

The canonical format (also recognized by check_solution.py):

    # HUBOLib canonical solution v1
    # instance = <name>
    # var_type = BIN | SPIN
    # n        = <n>
    # energy   = <v>
    # status   = optimal | best-known
    # source   = <comma-separated solver list>
    SOLUTION
    <native value>       # 0/1 for BIN, -1/+1 for SPIN
    <native value>
    ...
"""

import argparse
import os
import sys
from glob import glob

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS_DIR)
sys.path.insert(0, os.path.join(THIS_DIR, "..", "lib"))

from check_solution import (
    parse_solution,
    evaluate_hubo,
    detect_optimal_from_log,
)
from lp_utils import parse_hubo


SOLVER_PRIORITY = ["gurobi", "scip", "hues", "qbpp"]


def find_repo_root(start):
    d = os.path.abspath(start)
    while True:
        if os.path.isdir(os.path.join(d, "misc", "scripts")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def collect_instances(pdir):
    """Map instance basename -> canonical .hubo path under pdir."""
    out = {}
    for hubo in sorted(glob(os.path.join(pdir, "**", "*.hubo"), recursive=True)):
        # Skip anything that's already inside a solution/ folder.
        if os.sep + "solution" + os.sep in hubo:
            continue
        base = os.path.splitext(os.path.basename(hubo))[0]
        prev = out.get(base)
        if prev is None:
            out[base] = hubo
            continue
        # Prefer paths under models/.
        prev_in_models = "models" + os.sep in prev
        new_in_models = "models" + os.sep in hubo
        if new_in_models and not prev_in_models:
            out[base] = hubo
    return out


def to_native(vals, n_vars, value_space, var_type):
    """Project parsed vals to native space, filling missing indices."""
    out = []
    if value_space == "binary":
        for i in range(n_vars):
            raw = vals.get(i, 0)
            out.append(2 * raw - 1 if var_type == "SPIN" else raw)
    else:
        default = 1 if var_type == "SPIN" else 0
        for i in range(n_vars):
            out.append(vals.get(i, default))
    return out


def write_canonical(path, instance, inst, energy, status, sources, native_vals):
    lines = [
        "# HUBOLib canonical solution v1",
        f"# instance = {instance}",
        f"# var_type = {inst.var_type}",
        f"# n        = {inst.n_vars}",
        f"# energy   = {energy:.12g}",
        f"# status   = {status}",
        f"# source   = {', '.join(sources)}",
        "SOLUTION",
    ]
    lines.extend(str(int(v)) for v in native_vals)
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def write_readme(path, problem_name, rows):
    with open(path, "w") as f:
        f.write(f"# Consolidated solutions: {problem_name}\n\n")
        f.write(
            "Best-known solution per instance, aggregated across "
            f"{', '.join(SOLVER_PRIORITY)}. "
            "`.opt.sol` files have at least one solver claiming proven "
            "optimality at this energy (cross-checked against any other "
            "optimal claims); `.bst.sol` files are the best known so far.\n\n"
        )
        f.write("| Instance | n | Energy | Status | Source(s) |\n")
        f.write("|---|---:|---:|---|---|\n")
        for r in rows:
            f.write(
                f"| {r['instance']} | {r['n']} | "
                f"{r['energy']:.10g} | {r['status']} | "
                f"{', '.join(r['sources'])} |\n"
            )


def process_instance(inst_name, hubo_path, pdir, tol):
    """Collect all solver outputs for one instance and return a chosen row."""
    inst = parse_hubo(hubo_path)
    candidates = []
    for solver in SOLVER_PRIORITY:
        sol_path = os.path.join(pdir, "results", solver, "solutions",
                                f"{inst_name}.sol")
        if not os.path.isfile(sol_path):
            continue
        _reported, _model, vals, space, fmt, optimal = parse_solution(sol_path)
        if fmt is None or not vals:
            continue
        if optimal is None:
            optimal = detect_optimal_from_log(sol_path, fmt)
        if max(vals.keys(), default=-1) >= inst.n_vars:
            continue  # malformed
        computed = evaluate_hubo(inst, vals, space)
        candidates.append({
            "energy": computed,
            "optimal": bool(optimal),
            "solver": solver,
            "vals": vals,
            "space": space,
            "path": sol_path,
        })

    if not candidates:
        return inst, None

    candidates.sort(key=lambda c: (
        c["energy"],
        0 if c["optimal"] else 1,
        SOLVER_PRIORITY.index(c["solver"]),
    ))
    best = candidates[0]
    ref = max(1.0, abs(best["energy"]))
    tied = [c for c in candidates
            if abs(c["energy"] - best["energy"]) <= tol * ref]
    any_optimal = any(c["optimal"] for c in tied)
    if any_optimal:
        sources = [c["solver"] for c in tied if c["optimal"]]
    else:
        sources = [c["solver"] for c in tied]
    # Dedupe preserving solver priority order.
    seen = set()
    sources = [s for s in sources if not (s in seen or seen.add(s))]
    sources.sort(key=SOLVER_PRIORITY.index)
    return inst, {
        "best": best,
        "any_optimal": any_optimal,
        "sources": sources,
    }


EXCLUDED_REPO_SUFFIXES = ("random-spin-glass",)


def _is_excluded_repo(name):
    return any(name.endswith(suf) for suf in EXCLUDED_REPO_SUFFIXES)


def consolidate(repo_root, tol):
    problem_dirs = sorted(
        d for d in glob(os.path.join(repo_root, "[0-9]*"))
        if os.path.isdir(d) and not _is_excluded_repo(os.path.basename(d))
    )
    if not problem_dirs:
        print(f"no problem directories found under {repo_root}", file=sys.stderr)
        return 1

    grand = {"opt": 0, "bst": 0, "skipped": 0}

    for pdir in problem_dirs:
        problem_name = os.path.basename(pdir)
        instances = collect_instances(pdir)
        if not instances:
            print(f"{problem_name}: no instances, skipping")
            continue

        sol_dir = os.path.join(pdir, "solution")
        os.makedirs(sol_dir, exist_ok=True)

        rows = []
        per_problem = {"opt": 0, "bst": 0, "skipped": 0}

        for inst_name in sorted(instances):
            hubo_path = instances[inst_name]
            inst, choice = process_instance(inst_name, hubo_path, pdir, tol)
            if choice is None:
                per_problem["skipped"] += 1
                continue
            best = choice["best"]
            status = "optimal" if choice["any_optimal"] else "best-known"
            suffix = ".opt.sol" if choice["any_optimal"] else ".bst.sol"
            out_path = os.path.join(sol_dir, f"{inst_name}{suffix}")
            native = to_native(best["vals"], inst.n_vars, best["space"],
                               inst.var_type)
            write_canonical(out_path, inst_name, inst, best["energy"], status,
                            choice["sources"], native)
            rows.append({
                "instance": inst_name,
                "n": inst.n_vars,
                "energy": best["energy"],
                "status": status,
                "sources": choice["sources"],
            })
            per_problem["opt" if choice["any_optimal"] else "bst"] += 1

        write_readme(os.path.join(sol_dir, "README.md"), problem_name, rows)

        for k, v in per_problem.items():
            grand[k] += v
        print(
            f"{problem_name}: {per_problem['opt']} optimal, "
            f"{per_problem['bst']} best-known, "
            f"{per_problem['skipped']} skipped"
        )

    print()
    print(f"total: {grand['opt']} .opt.sol, {grand['bst']} .bst.sol, "
          f"{grand['skipped']} skipped")
    return 0


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--repo-root", default=None,
                    help="HUBOLib repo root (auto-detected by default)")
    ap.add_argument("--tol", type=float, default=1e-6,
                    help="relative tolerance when grouping ties on energy")
    args = ap.parse_args()
    repo_root = args.repo_root or find_repo_root(os.getcwd())
    if repo_root is None:
        print("could not locate repo root", file=sys.stderr)
        sys.exit(2)
    sys.exit(consolidate(repo_root, args.tol))


if __name__ == "__main__":
    main()
