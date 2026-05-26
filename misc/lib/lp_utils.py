"""
Shared utilities for converting HUBO/HUSO instances to LP / QP files via
PySCIPOpt.

Three model builders are provided:

  build_linearization
      Standard "term linearization" (Glover-Woolsey) for binary or
      spin-expanded-to-binary instances.  Always produces a *bounded* LP
      (every variable lives in [0,1]), but for HUSO inputs the bound is
      typically very loose because the spin->binary expansion multiplies
      coefficients by 2^k per degree-k term.

  build_parity_linearization     [HUSO-only, much tighter LP]
      Native spin formulation: each spin monomial s_T is represented by a
      parity bit u_T in {0,1} with  u_T = sum_{i in T}(1 - x_i)  (mod 2),
      enforced by an integer slack q_T >= 0.  The exported LP has no 2^k
      coefficient blowup.

  build_quadratization
      Reduce every degree-k>=3 monomial to degree 2 via auxiliary variables
      whose defining relation is McCormick-linearized.  The remaining
      degree-2 product is kept as a *quadratic* term in the objective, so
      the exported model is a genuine MIQP / QUBO and not a fully linearized
      one.

All three handle the spin->binary translation s_i = 2 x_i - 1 correctly,
preserve the constant offset in the objective, and normalize repeated
indices (x^2 = x for BIN, s^2 = 1 for SPIN).
"""

from __future__ import annotations
from itertools import combinations
from collections import defaultdict, Counter


# ── Parsing ──────────────────────────────────────────────────────────────────

class HuboInstance:
    def __init__(self, n_vars, var_type, meta, terms, offset):
        self.n_vars = n_vars
        self.var_type = var_type      # "BIN" or "SPIN"
        self.meta = meta
        self.terms = terms            # list of (sorted_unique_index_tuple, coeff)
        self.offset = offset


def _normalize(indices, var_type):
    """Reduce repeated indices.  x_i^2 = x_i (BIN) ;  s_i^2 = 1 (SPIN)."""
    if var_type == "BIN":
        return tuple(sorted(set(indices)))
    counts = Counter(indices)
    return tuple(sorted(i for i, c in counts.items() if c % 2 == 1))


def parse_hubo(path: str) -> HuboInstance:
    meta, terms = {}, []
    n_vars, var_type, offset = None, "BIN", 0.0

    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("HUBO"):
                continue
            if line.startswith("META "):
                _, kv = line.split(" ", 1)
                k, v = kv.split("=", 1)
                meta[k] = v
            elif line.startswith("VAR_TYPE"):
                var_type = line.split()[1]
            elif line.startswith("N "):
                n_vars = int(line.split()[1])
            elif line.startswith("M "):
                continue
            elif line.startswith("OFFSET "):
                offset += float(line.split()[1])
            else:
                parts = line.split()
                if not parts:
                    continue
                try:
                    coeff = float(parts[-1])
                    indices = tuple(int(p) for p in parts[:-1])
                except ValueError:
                    continue
                if not indices:
                    offset += coeff
                else:
                    terms.append((indices, coeff))

    # Normalize and merge identical monomials at parse time.
    merged: dict = defaultdict(float)
    for idx, c in terms:
        norm = _normalize(idx, var_type)
        if not norm:
            offset += c                         # SPIN: s_i^2 ... s_j^2 = 1
        else:
            merged[norm] += c
    terms = [(k, v) for k, v in merged.items() if abs(v) > 1e-12]

    return HuboInstance(n_vars=n_vars, var_type=var_type, meta=meta,
                        terms=terms, offset=offset)


# ── Spin -> binary expansion at term level ──────────────────────────────────

def collect_binary_terms(inst: HuboInstance) -> tuple[list, float]:
    """Expand spin products via s_i = 2 x_i - 1 and merge by binary monomial."""
    total_offset = inst.offset
    collected: dict = defaultdict(float)

    for indices, coeff in inst.terms:
        if inst.var_type == "BIN":
            collected[indices] += coeff
            continue
        k = len(indices)
        for r in range(k + 1):
            scale = (-1) ** (k - r) * (2 ** r)
            for S in combinations(range(k), r):
                bin_idx = tuple(sorted(indices[j] for j in S))
                c = coeff * scale
                if not bin_idx:
                    total_offset += c
                else:
                    collected[bin_idx] += c

    out = [(idx, c) for idx, c in collected.items() if abs(c) > 1e-12]
    return out, total_offset


# ── PySCIPOpt helpers ───────────────────────────────────────────────────────

def _scip_model(name: str, lp_relax: bool):
    from pyscipopt import Model
    m = Model(name)
    m.hideOutput()
    vtype = "C" if lp_relax else "B"
    return m, vtype


def _set_objective(m, obj, const=0.0, sense="minimize"):
    """
    Set the SCIP objective robustly:

      1. The expression may be linear OR quadratic.  If SCIP's setObjective
         rejects the quadratic form, fall back to the pyscipopt nonlinear
         recipe (epigraph reformulation).
      2. The constant offset is pinned to a fixed dummy variable
         (_const_one with lb = ub = 1) instead of being left as a bare
         numeric term.  SCIP's CPLEX-LP writer wraps long objective lines
         and sometimes places a trailing constant on its own continuation
         line, e.g.

             Obj: +c1 x1 +c2 x2 ... +cN xN
              -27.62
             Subject to

         SCIP and HiGHS tolerate this; stricter readers (Gurobi, BARON,
         and various third-party LP parsers) interpret the orphan numeric
         token as a free variable name.  A free variable in a minimized
         LP is unbounded, hence the spurious "unbounded" status downstream.
         Pinning the offset to a fixed variable produces an unambiguous
         "+offset _const_one" term that every CPLEX-LP reader parses
         correctly.
    """
    if const:
        one = m.addVar("_const_one", vtype="C", lb=1.0, ub=1.0)
        obj = obj + const * one
    try:
        m.setObjective(obj, sense)
    except ValueError:
        from pyscipopt.recipes.nonlinear import set_nonlinear_objective
        set_nonlinear_objective(m, obj, sense=sense)


# ── Linearization (Glover-Woolsey) ──────────────────────────────────────────

def build_linearization(inst: HuboInstance, name: str = "linearization",
                        lp_relax: bool = False):
    """
    For each degree-k binary monomial Pi x_i with coefficient c (after spin
    expansion if the input is HUSO):

        deg 1:  add c x_i directly to the objective
        deg>=2: introduce y_T in [0,1] and constrain
                  y_T  <=  x_i             for every i in T
                  y_T  >=  sum_{i in T} x_i  - (k-1)

    The LP is bounded (every variable lies in [0,1]), but for HUSO inputs the
    bound is typically very loose because spin->binary expansion blows up
    coefficients by 2^k per degree-k term.  Use build_parity_linearization
    for HUSO instances when a tighter LP is needed.
    """
    m, vtype = _scip_model(name, lp_relax)
    terms, offset = collect_binary_terms(inst)

    xs = [m.addVar(f"x{i}", vtype=vtype, lb=0, ub=1) for i in range(inst.n_vars)]

    obj = 0
    const_offset = float(offset)
    for idx, coeff in terms:
        if len(idx) == 1:
            obj += coeff * xs[idx[0]]
            continue
        tag = "_".join(map(str, idx))
        y = m.addVar(f"y_{tag}", vtype=vtype, lb=0, ub=1)
        obj += coeff * y
        k = len(idx)
        for xi in idx:
            m.addCons(y - xs[xi] <= 0, name=f"ub_{tag}_x{xi}")
        m.addCons(y - sum(xs[xi] for xi in idx) >= -(k - 1), name=f"lb_{tag}")

    _set_objective(m, obj, const_offset, "minimize")
    return m


# ── Parity linearization (HUSO native, no 2^k blowup) ───────────────────────

def build_parity_linearization(inst: HuboInstance,
                               name: str = "parity_linearization",
                               lp_relax: bool = False):
    """
    Native spin linearization for HUSO instances (var_type == "SPIN").

    For each spin monomial Pi s_i (|T|>=2 after normalization) introduce:

        u_T in {0,1}   parity bit, with  s_T = 1 - 2 u_T
        q_T >= 0 (integer)   slack
        sum_{i in T} (1 - x_i)  =  u_T + 2 q_T            (parity equation)

    where x_i = (1 + s_i)/2 in {0,1}.  The objective becomes

        offset + sum_{|T|=1}  c_T (2 x_i - 1)
               + sum_{|T|>=2} c_T (1 - 2 u_T)

    This avoids the 2^k coefficient blowup of spin->binary expansion and
    typically gives a substantially tighter LP relaxation.
    """
    if inst.var_type != "SPIN":
        raise ValueError("build_parity_linearization is HUSO-only "
                         f"(got VAR_TYPE={inst.var_type})")

    m, vtype = _scip_model(name, lp_relax)
    xs = [m.addVar(f"x{i}", vtype=vtype, lb=0, ub=1) for i in range(inst.n_vars)]

    obj = 0
    const_offset = float(inst.offset)
    for idx, coeff in inst.terms:
        if len(idx) == 1:
            # c * s_i = 2c x_i - c
            obj += 2.0 * coeff * xs[idx[0]]
            const_offset -= coeff
            continue
        tag = "_".join(map(str, idx))
        u = m.addVar(f"u_{tag}", vtype=vtype, lb=0, ub=1)
        # q is a nonneg integer slack; relaxed continuous if lp_relax=True.
        q_vtype = "C" if lp_relax else "I"
        q_ub = (len(idx) // 2) * 1.0
        q = m.addVar(f"q_{tag}", vtype=q_vtype, lb=0, ub=q_ub)
        # sum (1 - x_i)  =  u + 2 q   <=>   |T| - sum x_i - u - 2 q = 0
        m.addCons(sum(xs[i] for i in idx) + u + 2 * q == len(idx),
                  name=f"par_{tag}")
        # c * s_T = c (1 - 2 u_T) = c - 2c u_T
        obj += -2.0 * coeff * u
        const_offset += coeff

    _set_objective(m, obj, const_offset, "minimize")
    return m


# ── Quadratization (true quadratic model, MIQP/QUBO) ────────────────────────

def build_quadratization(inst: HuboInstance, name: str = "quadratization",
                         lp_relax: bool = False):
    """
    Reduce every degree-k>=3 monomial to degree 2 via hierarchical folding:

        z_1 = x_{i1} . x_{i2}
        z_2 = z_1   . x_{i3}
        ...
        z_{k-2} = z_{k-3} . x_{i_{k-1}}
        objective contribution:  c * z_{k-2} * x_{i_k}    (kept QUADRATIC)

    Each auxiliary z is defined by McCormick (z<=a, z<=b, z>=a+b-1), which is
    exact for binary a,b.  The *last* product is kept as a quadratic term in
    the objective, so the exported model is a genuine MIQP / QUBO and not a
    fully linearized model.  Degree-2 monomials are placed directly in the
    objective as quadratic terms (no auxiliary).
    """
    m, vtype = _scip_model(name, lp_relax)
    terms, offset = collect_binary_terms(inst)

    xs = [m.addVar(f"x{i}", vtype=vtype, lb=0, ub=1) for i in range(inst.n_vars)]
    counter = [0]

    def mccormick(a, b, tag):
        counter[0] += 1
        z = m.addVar(f"z_{tag}_{counter[0]}", vtype=vtype, lb=0, ub=1)
        m.addCons(z - a <= 0,        name=f"mc_uba_{tag}_{counter[0]}")
        m.addCons(z - b <= 0,        name=f"mc_ubb_{tag}_{counter[0]}")
        m.addCons(z - a - b >= -1,   name=f"mc_lb_{tag}_{counter[0]}")
        return z

    obj = 0
    const_offset = float(offset)
    for idx, coeff in terms:
        k = len(idx)
        if k == 1:
            obj += coeff * xs[idx[0]]
        elif k == 2:
            obj += coeff * xs[idx[0]] * xs[idx[1]]              # quadratic
        else:
            tag = "_".join(map(str, idx))
            cur = xs[idx[0]]
            # Reduce first k-1 factors to a single auxiliary via McCormick.
            for step, vi in enumerate(idx[1:-1]):
                cur = mccormick(cur, xs[vi], f"{tag}_s{step}")
            # Keep the LAST product as a quadratic objective term.
            obj += coeff * cur * xs[idx[-1]]                    # quadratic

    _set_objective(m, obj, const_offset, "minimize")
    return m