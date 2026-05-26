"""Build a compact LaTeX table showing the linearization blow-up per family.

For each problem family we pick a representative instance bucket — the largest
available degree `p` and, within that, the largest `n` — and median over seeds
to report:

* native HUBO size (n, m, p)
* per-solver variable counts post-presolve (HUES, QBPP, Gurobi, SCIP)
* SCIP constraint count post-presolve
* the expansion ratio (max(Gurobi, SCIP) vars / n) as the blow-up headline

HUES and QBPP solve the native HUBO directly. Gurobi quadratizes the
polynomial — disaggregating into bilinear sub-expressions and adding
auxiliary product variables — then solves a non-convex MIQCP. SCIP linearizes
each monomial via AND-constraints over auxiliary variables and solves the
resulting MILP. Both reformulations blow up with degree, but Gurobi's
quadratization tends to be a few-× more compact than SCIP's full
linearization for HUBOs (a single bilinear constraint vs. multiple linear
AND-constraints per product). The post-presolve column counts are parsed
directly from each solver's log.
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent
METRICS = ROOT / "metrics"
OUT = ROOT / "tables" / "linearization_explosion.tex"

_GUROBI_PRESOLVED_RE = re.compile(
    r"^Presolved:\s+(\d+)\s+rows,\s+(\d+)\s+columns,\s+(\d+)\s+nonzeros"
)
_GUROBI_DISAGG_RE = re.compile(
    r"^Added\s+(\d+)\s+variables to disaggregate expressions"
)
_GUROBI_BILINEAR_RE = re.compile(
    r"^Presolved model has\s+(\d+)\s+bilinear constraint"
)


def parse_gurobi_log(path: Path) -> dict[str, int] | None:
    """Extract post-presolve columns/rows and aux counts from a Gurobi log.

    Returns ``None`` if the presolve line is absent (e.g. truncated log).
    """
    rows = cols = nz = disagg = bilinear = None
    with path.open() as f:
        for line in f:
            if rows is None and (m := _GUROBI_PRESOLVED_RE.match(line)):
                rows, cols, nz = int(m.group(1)), int(m.group(2)), int(m.group(3))
            elif disagg is None and (m := _GUROBI_DISAGG_RE.match(line)):
                disagg = int(m.group(1))
            elif bilinear is None and (m := _GUROBI_BILINEAR_RE.match(line)):
                bilinear = int(m.group(1))
            if rows is not None and disagg is not None and bilinear is not None:
                break
    if rows is None:
        return None
    return {
        "gur_pre_vars": cols,
        "gur_pre_cons": rows,
        "gur_pre_nz":   nz,
        "gur_disagg":   disagg or 0,
        "gur_bilinear": bilinear or 0,
    }

FAMILY_LABEL: dict[str, str] = {
    "01-p-spin":                r"$p$-spin spin glass",
    "02-labs-golay":            r"LABS / Golay",
    "03-max-xor-sat":           r"MAX-XOR-$k$-SAT",
    "04-mixed-spin-cauchy":     r"mixed-degree Cauchy",
    "05-sourlas-codes":         r"Sourlas code",
    "06-costas-arrays":         r"Costas array",
    "07-densest-subhypergraph": r"densest sub-hypergraph",
    "08-cover-problems":        r"hitting set",
    "09-random-hubo":           r"random degree-$k$ HUBO",
}


def _load(name: str) -> list[dict[str, str]]:
    with (METRICS / name).open() as f:
        return list(csv.DictReader(f))


def _key_index(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    return {r["instance"]: r for r in rows}


def _load_gurobi_presolve(family: str, instance_key: str) -> dict[str, int] | None:
    log = REPO_ROOT / family / "results" / "gurobi" / "logs" / f"{instance_key}.log"
    if not log.is_file():
        return None
    return parse_gurobi_log(log)


def collect() -> dict[tuple[str, int, int], dict[str, float]]:
    scip = _key_index(_load("scip_results.csv"))
    gur = _key_index(_load("gurobi_results.csv"))
    hue = _key_index(_load("hues_results.csv"))
    qbp = _key_index(_load("qbpp_results.csv"))
    inst = _load("instance_metrics.csv")

    buckets: dict[tuple[str, int, int], list[dict[str, int]]] = defaultdict(list)
    for r in inst:
        k = r["instance"].replace(".hubo", "")
        if not (k in scip and k in gur and k in hue and k in qbp):
            continue
        gur_pre = _load_gurobi_presolve(r["problem_repo"], k)
        if gur_pre is None:
            continue
        key = (r["problem_repo"], int(r["max_degree"]), int(r["n_vars"]))
        buckets[key].append({
            "m":            int(r["n_terms"]),
            "hues_vars":    int(hue[k]["n_vars"]),
            "qbpp_vars":    int(qbp[k]["n_vars"]),
            "gur_pre_vars": gur_pre["gur_pre_vars"],
            "gur_pre_cons": gur_pre["gur_pre_cons"],
            "gur_bilinear": gur_pre["gur_bilinear"],
            "scip_vars":    int(scip[k]["n_vars"]),
            "scip_cons":    int(scip[k]["n_constraints"]),
        })

    summary: dict[tuple[str, int, int], dict[str, float]] = {}
    fields = ("m", "hues_vars", "qbpp_vars", "gur_pre_vars", "gur_pre_cons",
              "gur_bilinear", "scip_vars", "scip_cons")
    for key, items in buckets.items():
        summary[key] = {f: int(median(i[f] for i in items)) for f in fields}
        summary[key]["n_seeds"] = len(items)
    return summary


def pick_representative(summary, fam: str) -> tuple[int, int]:
    keys = [(p, n) for (f, p, n) in summary if f == fam]
    if not keys:
        raise KeyError(fam)
    p_max = max(p for p, _ in keys)
    n_max = max(n for p, n in keys if p == p_max)
    return p_max, n_max


def fmt_int(x: float) -> str:
    return f"{int(x):,}".replace(",", r"\,")


def build_latex(summary) -> str:
    families = sorted({f for (f, _, _) in summary})

    lines: list[str] = []
    lines.append(r"% Auto-generated by misc/scripts/build_linearization_table.py — do not edit by hand.")
    lines.append(r"\begin{table}[!ht]")
    lines.append(r"  \centering")
    lines.append(r"  \small")
    lines.append(r"  \caption{Problem-size blow-up under reformulation. For each family we")
    lines.append(r"  pick the largest available $(p, n)$ point and median over seeds. HUES and")
    lines.append(r"  QUBO++ solve the native HUBO (column count equals $n$). Gurobi quadratizes")
    lines.append(r"  the polynomial into bilinear sub-expressions and solves a non-convex")
    lines.append(r"  MIQCP; SCIP linearizes each monomial via AND-constraints and solves the")
    lines.append(r"  resulting MILP. Gurobi/SCIP columns are post-presolve from the solver")
    lines.append(r"  logs. The right-most column is the larger of the two reformulated variable")
    lines.append(r"  counts divided by the native $n$.}")
    lines.append(r"  \label{tab:linearization-explosion}")
    lines.append(r"  \begin{adjustbox}{width=1.0\textwidth,center=\textwidth}")
    lines.append(r"  \begin{tabular}{lrrr|rr|rr|rr|r}")
    lines.append(r"    \toprule")
    lines.append(r"     & & & & \multicolumn{2}{|c}{native HUBO} & \multicolumn{2}{|c}{Gurobi (quadratized)} & \multicolumn{2}{|c}{SCIP (linearized)} & \\")
    lines.append(r"    \cmidrule(lr){5-6} \cmidrule(lr){7-8} \cmidrule(lr){9-10}")
    lines.append(r"    Family & $n$ & $p$ & $m$ & HUES & QUBO++ & vars & cons & vars & cons & blow-up \\")
    lines.append(r"    \midrule")

    for fam in families:
        p, n = pick_representative(summary, fam)
        s = summary[(fam, p, n)]
        label = FAMILY_LABEL.get(fam, fam.replace("_", r"\_"))
        ratio = max(s["gur_pre_vars"], s["scip_vars"]) / n
        lines.append(
            f"    {label} & {n} & {p} & {fmt_int(s['m'])} & "
            f"{n} & {n} & "
            f"{fmt_int(s['gur_pre_vars'])} & {fmt_int(s['gur_pre_cons'])} & "
            f"{fmt_int(s['scip_vars'])} & {fmt_int(s['scip_cons'])} & "
            f"{ratio:.1f}$\\times$ \\\\"
        )

    lines.append(r"    \bottomrule")
    lines.append(r"  \end{tabular}")
    lines.append(r"  \end{adjustbox}")
    lines.append(r"\end{table}")
    return "\n".join(lines) + "\n"


def main() -> None:
    summary = collect()
    OUT.write_text(build_latex(summary))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
