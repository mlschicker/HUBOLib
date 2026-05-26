#!/usr/bin/env python3
"""
HUBO solution checker.

Reads a solution file written by one of the supported solvers, locates the
matching .hubo instance by basename, evaluates the HUBO polynomial at the
given assignment, and compares the result against the reported objective.

Each solution is also tagged with whether the solver claimed it as *optimal*
(see "Optimality detection" below). After all solutions have been processed,
the checker cross-checks every instance that has more than one optimal
claim: all optimal-marked computed energies must agree within --tol, or the
checker exits with an error.

Supported solution formats (auto-detected from the file header / structure):

  * Gurobi .sol
        # Solution for model <name>
        # Objective value = <v>
        x[0] 1
        x[1] 0
        ...
    For SPIN inputs solved with gurobi_nl_spin.py the variables are written
    as s[i] in native space, e.g. `s[0] -1`, `s[1] 1`. Both forms are parsed.

  * SCIP   .sol (as written by pyscipopt's writeBestSol)
        objective value:                    <v>
        x0                                  1   (obj:0)
        x2                                  1   (obj:0)
        ...
        z                                   <v> (obj:1)   # aux var, ignored
    Only nonzero variables are listed; missing entries default to 0.
    Variables in the model built by scip_nl.py are named x0..x{n-1}.

  * HUES (Hues) .sol
        # Hues solution file
        STATUS Optimal
        OBJECTIVE <v>
        ...
        SOLUTION
        s0 = 1
        s1 = -1
        ...
    Variables are reported in their native space: -1/+1 for SPIN, 0/1 for BIN.

  * QBPP runner .sol
        # QBPP runner solution
        # energy   = <v>
        # var_type = SPIN
        ...
        -1
        1
        *           # free variable, eliminated by simplify
        ...
    One value per line, implicitly 0-indexed. Values are native.

  * HUBOLib canonical .opt.sol / .bst.sol (written by consolidate_solutions.py)
        # HUBOLib canonical solution v1
        # instance = <name>
        # var_type = SPIN
        # n        = <n>
        # energy   = <v>
        # status   = optimal | best-known
        # source   = <solvers>
        SOLUTION
        -1
        1
        ...
    One native value per line, 0-indexed. Optimality from `# status`.

Optimality detection:
  * HUES   : "STATUS Optimal" line in the .sol file.
  * QBPP   : "# solver = exhaustive" line in the .sol file.
  * Gurobi : "Optimal solution found" in the sibling log file
             (.../<solver>/logs/<basename>.log).
  * SCIP   : "SCIP Status        : problem is solved [optimal solution found]"
             in the sibling log file.
  Solutions without one of these markers are treated as "not known optimal"
  and skipped during cross-checking.

Usage:
  python check_solution.py <path>                 # file or directory
  python check_solution.py <path> --hubo-root DIR # where to search for .hubo
  python check_solution.py <path> --tol 1e-6      # numeric tolerance

The HUBO file is located by recursive search: for a solution
`<basename>.sol`, the script looks for a file named `<basename>.hubo`
anywhere beneath --hubo-root (default: the HUBOLib repo root).
"""

import argparse
import os
import re
import sys
from collections import defaultdict
from glob import glob

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../lib"))
from lp_utils import parse_hubo


# ---------- Format detection ----------------------------------------------

GUROBI_HEADER_RE = re.compile(r"^\s*#\s*Solution for model\b", re.IGNORECASE)
HUES_HEADER_RE = re.compile(r"Hues", re.IGNORECASE)
QBPP_HEADER_RE = re.compile(r"QBPP runner", re.IGNORECASE)
CANONICAL_HEADER_RE = re.compile(r"HUBOLib canonical solution", re.IGNORECASE)
SCIP_OBJ_RE = re.compile(r"^\s*objective value\s*:", re.IGNORECASE)

GUROBI_VAR_RE = re.compile(r"^\s*([xs])\[(\d+)\]\s+([-+0-9.eE]+)\s*$")
# Plain `x0`/`x1` (binary scip_nl.py) or `s0`/`s1` (scip_nl_spin.py, native ±1).
SCIP_VAR_RE = re.compile(r"^\s*([xs])(\d+)\s+([-+0-9.eE]+)")
HUES_VAR_RE = re.compile(r"^\s*[A-Za-z_]+(\d+)\s*=\s*([-+0-9.eE]+)\s*$")
QBPP_VAL_RE = re.compile(r"^\s*([-+0-9.eE]+|\*)\s*$")

GUROBI_OBJ_RE = re.compile(r"^\s*#\s*Objective value\s*=\s*([-+0-9.eEnaN]+)", re.IGNORECASE)
GUROBI_MODEL_RE = re.compile(r"^\s*#\s*Solution for model\s+(\S+)", re.IGNORECASE)
HUES_OBJ_RE = re.compile(r"^\s*OBJECTIVE\s+([-+0-9.eEnaN]+)", re.IGNORECASE)
HUES_STATUS_RE = re.compile(r"^\s*STATUS\s+(\S+)", re.IGNORECASE)
QBPP_ENERGY_RE = re.compile(r"^\s*#\s*energy\s*=\s*([-+0-9.eEnaN]+)", re.IGNORECASE)
QBPP_SOLVER_RE = re.compile(r"^\s*#\s*solver\s*=\s*(\S+)", re.IGNORECASE)
CANONICAL_STATUS_RE = re.compile(r"^\s*#\s*status\s*=\s*(\S+)", re.IGNORECASE)
CANONICAL_INSTANCE_RE = re.compile(r"^\s*#\s*instance\s*=\s*(\S+)", re.IGNORECASE)
SCIP_OBJ_VAL_RE = re.compile(r"^\s*objective value\s*:\s*([-+0-9.eEnaN]+)", re.IGNORECASE)


def detect_format(lines, sol_path=None):
    """Sniff out which solver wrote this .sol file.

    ``sol_path`` lets us distinguish formats that share an on-disk layout — in
    particular Xpress, whose ``xpress_nl.py`` writer mimics Gurobi's ``# Solution
    for model ... / x[i] <val>`` format intentionally so downstream tooling can
    reuse the Gurobi parser. We still want to *label* such files as Xpress so
    log-based optimality detection (and the per-solver summary) line up.
    """
    sniffed = None
    for line in lines[:10]:
        if CANONICAL_HEADER_RE.search(line):
            sniffed = "canonical"
            break
        if HUES_HEADER_RE.search(line):
            sniffed = "hues"
            break
        if QBPP_HEADER_RE.search(line):
            sniffed = "qbpp"
            break
        if GUROBI_HEADER_RE.match(line):
            sniffed = "gurobi"
            break
        if SCIP_OBJ_RE.match(line):
            sniffed = "scip"
            break
    if sniffed is None:
        # Fallback: look at the first data line.
        for line in lines:
            ls = line.strip()
            if not ls or ls.startswith("#"):
                continue
            if GUROBI_VAR_RE.match(line):
                sniffed = "gurobi"
            elif HUES_VAR_RE.match(line):
                sniffed = "hues"
            elif SCIP_VAR_RE.match(line):
                sniffed = "scip"
            elif QBPP_VAL_RE.match(line):
                sniffed = "qbpp"
            break

    # Path-based override: Xpress writes Gurobi-format .sols, so the content
    # sniffer mis-labels them. Distinguish by the ``/xpress/`` or
    # ``/xpress_spin/`` results-directory marker.
    if sniffed == "gurobi" and sol_path is not None:
        norm = os.path.normpath(sol_path).replace(os.sep, "/")
        if "/xpress/" in norm or "/xpress_spin/" in norm:
            return "xpress"
    return sniffed


# ---------- Per-format parsers --------------------------------------------

def _to_int(v):
    """Round near-integer floats; needed because solvers sometimes write 0.9999..."""
    return int(round(v))


def parse_gurobi(lines):
    obj, model, vals = None, None, {}
    # `x[i]` => binary 0/1; `s[i]` => native -1/+1 (gurobi_nl_spin.py).
    # We assume a single model uses one prefix consistently.
    space = "binary"
    for line in lines:
        m = GUROBI_MODEL_RE.match(line)
        if m:
            model = m.group(1)
            continue
        m = GUROBI_OBJ_RE.match(line)
        if m:
            try:
                obj = float(m.group(1))
            except ValueError:
                pass
            continue
        m = GUROBI_VAR_RE.match(line)
        if m:
            prefix = m.group(1)
            i = int(m.group(2))
            v = float(m.group(3))
            if prefix == "s":
                space = "native"
                vals[i] = _to_int(v)
            else:
                vals[i] = 1 if v > 0.5 else 0
    # Optimality not encoded in .sol; resolved later from the sibling log.
    return obj, model, vals, space, None


def parse_scip(lines):
    obj, vals = None, {}
    # scip_nl.py writes `x<i>` (binary 0/1); scip_nl_spin.py writes `s<i>` (native
    # ±1). A single .sol uses one prefix consistently, so we infer the value
    # space from whichever prefix we see.
    space = "binary"
    for line in lines:
        ls = line.strip()
        if not ls or ls.startswith("#"):
            continue
        m = SCIP_OBJ_VAL_RE.match(ls)
        if m:
            try:
                obj = float(m.group(1))
            except ValueError:
                pass
            continue
        m = SCIP_VAR_RE.match(ls)
        if m:
            prefix = m.group(1)
            i = int(m.group(2))
            v = float(m.group(3))
            if prefix == "s":
                space = "native"
                vals[i] = _to_int(v)
            else:
                vals[i] = 1 if v > 0.5 else 0
        # any non-matching line (e.g. `z <v> (obj:1)`) is ignored
    # Optimality not encoded in .sol; resolved later from the sibling log.
    return obj, None, vals, space, None


def parse_hues(lines):
    obj, vals = None, {}
    optimal = False
    in_solution = False
    for line in lines:
        ls = line.strip()
        if not ls:
            continue
        if ls.upper().startswith("SOLUTION"):
            in_solution = True
            continue
        m = HUES_STATUS_RE.match(ls)
        if m:
            optimal = m.group(1).lower() == "optimal"
            continue
        m = HUES_OBJ_RE.match(ls)
        if m:
            try:
                obj = float(m.group(1))
            except ValueError:
                pass
            continue
        if in_solution:
            m = HUES_VAR_RE.match(ls)
            if m:
                i = int(m.group(1))
                vals[i] = _to_int(float(m.group(2)))
    return obj, None, vals, "native", optimal


# QBPP solvers that guarantee global optimality. Heuristic solvers
# (annealing, tabu, ...) would produce upper bounds, not optima.
QBPP_OPTIMAL_SOLVERS = {"exhaustive"}


def parse_qbpp(lines):
    obj, vals = None, {}
    optimal = False
    idx = 0
    for line in lines:
        ls = line.strip()
        if not ls:
            continue
        if ls.startswith("#"):
            m = QBPP_ENERGY_RE.match(ls)
            if m:
                try:
                    obj = float(m.group(1))
                except ValueError:
                    pass
                continue
            m = QBPP_SOLVER_RE.match(ls)
            if m:
                optimal = m.group(1).lower() in QBPP_OPTIMAL_SOLVERS
            continue
        if ls == "*":
            idx += 1  # free var, leave unset (default in evaluator)
            continue
        try:
            v = float(ls)
        except ValueError:
            continue
        vals[idx] = _to_int(v)
        idx += 1
    return obj, None, vals, "native", optimal


def parse_canonical(lines):
    """Parse a HUBOLib canonical solution file (see module docstring)."""
    obj, vals = None, {}
    optimal = False
    instance = None
    idx = 0
    in_solution = False
    for line in lines:
        ls = line.strip()
        if not ls:
            continue
        if ls.upper().startswith("SOLUTION"):
            in_solution = True
            continue
        if ls.startswith("#"):
            m = QBPP_ENERGY_RE.match(ls)
            if m:
                try:
                    obj = float(m.group(1))
                except ValueError:
                    pass
                continue
            m = CANONICAL_STATUS_RE.match(ls)
            if m:
                optimal = m.group(1).lower() == "optimal"
                continue
            m = CANONICAL_INSTANCE_RE.match(ls)
            if m:
                instance = m.group(1)
            continue
        if not in_solution:
            continue
        try:
            v = float(ls)
        except ValueError:
            continue
        vals[idx] = _to_int(v)
        idx += 1
    # Reuse the `model_name` slot to carry the canonical instance hint, so
    # check_one can look up the matching .hubo by its real basename rather
    # than the multi-suffixed filename ("foo.opt.sol" -> base would be "foo.opt").
    return obj, instance, vals, "native", optimal


PARSERS = {
    "gurobi": parse_gurobi,
    "xpress": parse_gurobi,  # Xpress writes Gurobi-format .sol files.
    "scip": parse_scip,
    "hues": parse_hues,
    "qbpp": parse_qbpp,
    "canonical": parse_canonical,
}


def parse_solution(path):
    """Return (reported_obj, model_name, vals_dict, value_space, fmt, optimal)."""
    with open(path) as f:
        lines = f.readlines()
    fmt = detect_format(lines, sol_path=path)
    if fmt is None:
        return None, None, {}, None, None, None
    obj, model, vals, space, optimal = PARSERS[fmt](lines)
    return obj, model, vals, space, fmt, optimal


# ---------- Log-based optimality detection (Gurobi / SCIP) ----------------

GUROBI_LOG_OPTIMAL_RE = re.compile(r"Optimal solution found", re.IGNORECASE)
SCIP_LOG_OPTIMAL_RE = re.compile(
    r"SCIP Status\s*:.*\[optimal solution found\]", re.IGNORECASE)
# Xpress prints "*** Search completed ***" on proven optimality;
# "*** Search unfinished ***" if it hit the time limit.
XPRESS_LOG_OPTIMAL_RE = re.compile(r"\*\*\*\s*Search completed\s*\*\*\*")
XPRESS_LOG_UNFINISHED_RE = re.compile(r"\*\*\*\s*Search unfinished\s*\*\*\*")


def _sibling_log_path(sol_path):
    """Map .../<solver>/solutions/<name>.sol -> .../<solver>/logs/<name>.log."""
    head, tail = os.path.split(os.path.abspath(sol_path))
    parent, leaf = os.path.split(head)
    if leaf != "solutions":
        return None
    log_dir = os.path.join(parent, "logs")
    base, _ = os.path.splitext(tail)
    return os.path.join(log_dir, base + ".log")


def detect_optimal_from_log(sol_path, fmt):
    """Return True/False/None depending on whether the sibling log marks optimality.

    None means we couldn't tell (no log file, or no recognizable status line).
    """
    if fmt not in ("gurobi", "scip", "xpress"):
        return None
    log_path = _sibling_log_path(sol_path)
    if not log_path or not os.path.isfile(log_path):
        return None
    if fmt == "xpress":
        # Xpress: "*** Search completed ***" => optimal; "*** Search unfinished ***"
        # => not optimal (time/memory/etc. limit hit before the tree closed).
        saw_unfinished = False
        with open(log_path, errors="replace") as f:
            for line in f:
                if XPRESS_LOG_OPTIMAL_RE.search(line):
                    return True
                if XPRESS_LOG_UNFINISHED_RE.search(line):
                    saw_unfinished = True
        return False if saw_unfinished else None
    pattern = GUROBI_LOG_OPTIMAL_RE if fmt == "gurobi" else SCIP_LOG_OPTIMAL_RE
    saw_status = False
    with open(log_path, errors="replace") as f:
        for line in f:
            if pattern.search(line):
                return True
            if fmt == "scip" and re.match(r"\s*SCIP Status\s*:", line, re.IGNORECASE):
                saw_status = True
    if fmt == "scip" and saw_status:
        return False
    if fmt == "gurobi":
        # Gurobi prints "Optimal solution found" iff optimal; absence => not optimal,
        # but only if we have any chance of having read the final summary. Treat the
        # presence of a "Best objective" line as proof the run finished cleanly.
        with open(log_path, errors="replace") as f:
            for line in f:
                if line.lstrip().startswith("Best objective"):
                    return False
    return None


# ---------- Evaluation ----------------------------------------------------

def evaluate_hubo(inst, vals, value_space):
    """Evaluate H at the assignment.

    value_space == 'binary': vals[i] ∈ {0,1}; for SPIN we apply s = 2x-1.
    value_space == 'native': vals[i] is already in the variable's native space
                             (0/1 for BIN, -1/+1 for SPIN).
    """
    if value_space == "binary":
        if inst.var_type == "SPIN":
            v = [2 * vals.get(i, 0) - 1 for i in range(inst.n_vars)]
        else:
            v = [vals.get(i, 0) for i in range(inst.n_vars)]
    else:  # native
        default = 1 if inst.var_type == "SPIN" else 0
        v = [vals.get(i, default) for i in range(inst.n_vars)]

    total = float(inst.offset)
    for idx, coeff in inst.terms:
        prod = 1
        for i in idx:
            prod *= v[i]
        total += coeff * prod
    return total


def find_hubo(basename, hubo_root):
    """Locate <basename>.hubo somewhere beneath hubo_root."""
    hits = glob(os.path.join(hubo_root, "**", f"{basename}.hubo"),
                recursive=True)
    if not hits:
        return None
    # Prefer the canonical model dir (models/<encoding>/instances/)
    hits.sort(key=lambda p: (0 if "models/" in p else 1, len(p)))
    return hits[0]


def check_one(sol_path, hubo_root, tol):
    """Check a single .sol file.

    Returns (status, computed, reported, fmt, optimal, instance, msg)
      * status   - "ok" / "MISMATCH" / "missing-hubo" / ...
      * computed - H evaluated at the parsed assignment, or None
      * reported - objective as written in the .sol file, or None
      * fmt      - detected solver format, or None
      * optimal  - True/False/None: whether the solver claims this is optimal
      * instance - canonical instance id (matched .hubo basename), or None
    """
    reported, model_name, vals, space, fmt, optimal = parse_solution(sol_path)
    if fmt is None:
        return ("unknown-format", None, reported, None, None, None,
                "could not detect solver format")
    # If the solver doesn't encode optimality in its .sol, fall back to its log.
    if optimal is None:
        optimal = detect_optimal_from_log(sol_path, fmt)
    if not vals:
        return ("empty-sol", None, reported, fmt, optimal, None,
                "no variable entries parsed")

    basename = os.path.splitext(os.path.basename(sol_path))[0]
    # Canonical files have a double extension like "<name>.opt.sol" or
    # "<name>.bst.sol"; splitext only strips ".sol" so strip the inner tag too.
    if basename.endswith((".opt", ".bst")):
        basename = basename.rsplit(".", 1)[0]
    hubo_path = find_hubo(basename, hubo_root)
    if hubo_path is None and model_name:
        hubo_path = find_hubo(model_name, hubo_root)
    if hubo_path is None:
        hint = basename if not model_name else f"{basename} or {model_name}"
        return ("missing-hubo", None, reported, fmt, optimal, None,
                f"no .hubo found for {hint}")

    instance = os.path.splitext(os.path.basename(hubo_path))[0]

    inst = parse_hubo(hubo_path)
    if max(vals.keys(), default=-1) >= inst.n_vars:
        return ("var-mismatch", None, reported, fmt, optimal, instance,
                f"solution has var index {max(vals.keys())} but instance has only n={inst.n_vars}")

    # Sanity check: native-space spins must be in {-1, +1}; binary in {0, 1}.
    if space == "native" and inst.var_type == "SPIN":
        bad = [i for i, v in vals.items() if v not in (-1, 1)]
        if bad:
            return ("bad-values", None, reported, fmt, optimal, instance,
                    f"native SPIN values not in {{-1,+1}} at indices {bad[:5]}")
    elif space == "binary" or (space == "native" and inst.var_type == "BIN"):
        bad = [i for i, v in vals.items() if v not in (0, 1)]
        if bad:
            return ("bad-values", None, reported, fmt, optimal, instance,
                    f"binary values not in {{0,1}} at indices {bad[:5]}")

    computed = evaluate_hubo(inst, vals, space)

    if reported is None:
        return ("no-reported", computed, None, fmt, optimal, instance,
                "solution had no reported objective")

    if abs(computed - reported) <= tol * max(1.0, abs(reported)):
        return ("ok", computed, reported, fmt, optimal, instance, "")
    return ("MISMATCH", computed, reported, fmt, optimal, instance,
            f"|computed - reported| = {abs(computed - reported):.6g}")


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("path", help=".sol file or directory containing .sol files")
    ap.add_argument(
        "--hubo-root",
        default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."),
        help="root dir to search for matching .hubo files (default: repo root)",
    )
    ap.add_argument("--tol", type=float, default=1e-6,
                    help="relative tolerance for objective comparison (default 1e-6)")
    ap.add_argument("--quiet", action="store_true",
                    help="only print failures and final summary")
    args = ap.parse_args()

    hubo_root = os.path.abspath(args.hubo_root)

    if os.path.isdir(args.path):
        sol_files = sorted(
            os.path.join(d, f)
            for d, _, fs in os.walk(args.path)
            for f in fs
            if f.endswith(".sol")
        )
    elif os.path.isfile(args.path):
        sol_files = [args.path]
    else:
        print(f"error: {args.path} is neither a file nor a directory", file=sys.stderr)
        sys.exit(2)

    if not sol_files:
        print(f"no .sol files found under {args.path}", file=sys.stderr)
        sys.exit(2)

    counts = {"ok": 0, "MISMATCH": 0, "missing-hubo": 0, "empty-sol": 0,
              "var-mismatch": 0, "no-reported": 0, "unknown-format": 0,
              "bad-values": 0}
    failures = []
    optimal_count = 0
    optimal_by_inst = defaultdict(list)  # instance -> [(computed, rel_path, fmt)]
    # Every successfully evaluated solution (optimal-marked or not) — needed to
    # catch a solver that claims OPTIMAL at a value some *other* solver
    # already beat with a feasible (but non-optimal-marked) solution.
    all_by_inst = defaultdict(list)      # instance -> [(computed, rel_path, fmt, optimal)]

    for sol_path in sol_files:
        (status, computed, reported, fmt, optimal,
         instance, msg) = check_one(sol_path, hubo_root, args.tol)
        counts[status] = counts.get(status, 0) + 1
        is_failure = status not in ("ok", "no-reported")
        rel = os.path.relpath(sol_path)
        tag = f"[{fmt}]" if fmt else "[?]"
        opt_tag = " (optimal)" if optimal else ""

        if computed is not None and instance is not None:
            all_by_inst[instance].append((computed, rel, fmt, bool(optimal)))
        if optimal and computed is not None and instance is not None:
            optimal_by_inst[instance].append((computed, rel, fmt))
            optimal_count += 1

        if status == "ok":
            line = f"[ ok ] {tag} {rel}  obj = {computed:.10g}{opt_tag}"
        elif status == "no-reported":
            line = (f"[info] {tag} {rel}  computed = {computed:.10g}{opt_tag}  "
                    f"(no reported obj in file)")
        elif status == "MISMATCH":
            line = (f"[FAIL] {tag} {rel}  computed = {computed:.10g}  "
                    f"reported = {reported:.10g}{opt_tag}  ({msg})")
            failures.append(rel)
        else:
            line = f"[FAIL] {tag} {rel}  {status}: {msg}"
            failures.append(rel)

        if not args.quiet or is_failure:
            print(line)

    # Cross-check: all solver-claimed optima for the same instance must agree.
    cross_check_failures = []
    if optimal_by_inst:
        print()
        print(f"cross-checking {optimal_count} optimal-marked solutions across "
              f"{len(optimal_by_inst)} instances")
        for instance, claims in sorted(optimal_by_inst.items()):
            if len(claims) < 2:
                continue
            vals = [v for v, _, _ in claims]
            vmin, vmax = min(vals), max(vals)
            ref = max(abs(v) for v in vals)
            if (vmax - vmin) > args.tol * max(1.0, ref):
                cross_check_failures.append(instance)
                print(f"[XCHK-FAIL] {instance}: optimal energies disagree "
                      f"(spread {vmax - vmin:.6g})")
                for v, path, fmt in claims:
                    print(f"           {fmt:>6}  {v:.10g}  {path}")

    # Cross-check: a solver's OPTIMAL claim is falsified if *any* other solver
    # found a strictly better feasible value (smaller, since we minimize) — even
    # when that other solver did not itself claim optimality. The all-optima-
    # agree check above only fires when ≥2 solvers both claim optimality at
    # mutually inconsistent values, so this catches the case where only one
    # solver mis-claims optimality.
    false_optimal_failures = []
    if optimal_by_inst:
        for instance, claims in sorted(all_by_inst.items()):
            opt_claims = [(v, rel, fmt) for v, rel, fmt, opt in claims if opt]
            if not opt_claims:
                continue
            vmin = min(v for v, *_ in claims)
            vmin_witness = next(
                (rel, fmt) for v, rel, fmt, _ in claims
                if abs(v - vmin) <= args.tol * max(1.0, abs(vmin))
            )
            ref = max(1.0, abs(vmin))
            for v, rel, fmt in opt_claims:
                if v - vmin > args.tol * ref:
                    false_optimal_failures.append((instance, rel))
                    print(f"[XCHK-FAIL] {instance}: {fmt} claims OPTIMAL at "
                          f"{v:.10g} but {vmin_witness[1]} found strictly "
                          f"better feasible {vmin:.10g}")
                    print(f"           claimed-optimal: {rel}")
                    print(f"           better feasible: {vmin_witness[0]}")

    print()
    print(f"checked {len(sol_files)} solutions: "
          f"{counts['ok']} ok, "
          f"{counts['MISMATCH']} mismatch, "
          f"{counts['missing-hubo']} missing hubo, "
          f"{counts['empty-sol']} empty sol, "
          f"{counts['var-mismatch']} var-mismatch, "
          f"{counts['bad-values']} bad-values, "
          f"{counts['unknown-format']} unknown-format, "
          f"{counts['no-reported']} no-reported-obj")
    print(f"optimal claims: {optimal_count}  "
          f"cross-checked instances with >1 optimum: "
          f"{sum(1 for c in optimal_by_inst.values() if len(c) > 1)}  "
          f"disagreements: {len(cross_check_failures)}  "
          f"false-optimal claims: {len(false_optimal_failures)}")

    sys.exit(0 if not failures and not cross_check_failures
                  and not false_optimal_failures else 1)


if __name__ == "__main__":
    main()
