# `misc/` Scripts Documentation

This document describes every script and library module shipped under `misc/`.
The tree is organized as follows:

```
misc/
├── benchlib/          # Python package: log parsers, instance metrics, catalog
├── lib/               # Standalone helpers (LP/QP model builders)
├── scripts/           # Executable Python scripts and shell drivers
│   └── plot_modules/  # Plotting subpackage used by plot_instances.py
├── metrics/           # Outputs of *collect_*.py* (CSVs, scaling logs)
├── plots/             # Outputs of plotting scripts (PDF/PNG)
├── tables/            # Generated LaTeX/Markdown tables
└── enumeration/       # Outputs of enumerate_solutions.py
```

Install once with `pip install -e misc/` to expose the `benchlib` package
(see [misc/pyproject.toml](pyproject.toml)).

---

## 1. `benchlib/` — Parsing and Metrics Library

Importable Python package. Public API is re-exported from
[benchlib/__init__.py](benchlib/__init__.py).

### [benchlib/catalog.py](benchlib/catalog.py)
Static catalog of benchmark problem repositories and instance sets. Defines
`PROBLEM_REPOS` mapping problem categories (labs, maxcut, maxsat, …) to solver
types and instance families, plus convenience accessors
`NATIVE_BIN_PROBLEMS` and `NATIVE_SPIN_PROBLEMS`. No functions — used as a
configuration constant by every consumer.

### [benchlib/hubo_metrics.py](benchlib/hubo_metrics.py)
Parses `.hubo` instance files and extracts structural metrics.
- **Key API:** `parse_hubo_metrics(path) -> HuboMetrics`
- **Output:** frozen dataclass with 12 fields (variable count, term count,
  degree distribution, density, coefficient stats, …)
- **Deps:** stdlib only (`pathlib`).

### [benchlib/hues_log.py](benchlib/hues_log.py)
Parser for `hues`/HUES solver logs (gurobi-logtools-style API).
- **Key API:** `parse_hues_log(path) -> HuesRun` (header dataclass + `progress`
  DataFrame of incumbent trajectory). Batch helpers `get_dataframe()` and
  `get_progress()`.
- **Extracts:** solver version, instance metadata, final
  incumbent/bound/time/TTS, status (Optimal/TimeLimit/Killed).
- **Deps:** `pandas`, `re`.

### [benchlib/qbpp_log.py](benchlib/qbpp_log.py)
Parser for QUBO++ runner logs.
- **Key API:** `parse_qbpp_log(path) -> QbppRun` plus `get_dataframe()` /
  `get_progress()` batch utilities.
- **Extracts:** solver, dimensions, scaling factor, final (unscaled)
  incumbent, wall time, TTS, status.
- **Deps:** `pandas`, `re`.

### [benchlib/scip_log.py](benchlib/scip_log.py)
Parser for SCIP solver logs.
- **Key API:** `parse_scip_log(path) -> ScipRun`. Recovers missing summary
  blocks from the progress table when SCIP is killed.
- **Extracts:** problem dimensions, node count, wall time, MIP gap, TTS,
  status (Optimal/TimeLimit/NodeLimit/MemLimit/…).
- **Deps:** `pandas`, `re`.

### [benchlib/xpress_log.py](benchlib/xpress_log.py)
Parser for FICO Xpress solver logs.
- **Key API:** `parse_xpress_log(path) -> XpressRun`. Handles both root-cut
  and tree-search table rows.
- **Extracts:** original dimensions, node count, solutions found, final
  bound, wall time, TTS, status.
- **Deps:** `pandas`, `re`.

---

## 2. `lib/` — Modeling Helpers

### [lib/lp_utils.py](lib/lp_utils.py)
Utilities for converting HUBO/HUSO instances into LP/QP models via
PySCIPOpt.
- **Key class:** `HuboInstance` (parsed polynomial representation).
- **Key functions:**
  - `parse_hubo(path) -> HuboInstance`
  - `build_linearization()`        — Glover-Woolsey (BIN/HUSO)
  - `build_parity_linearization()` — native SPIN, no 2^k blowup
  - `build_quadratization()`       — degree-2 MIQP via McCormick
- All builders return PySCIPOpt `Model` objects; handles spin↔binary
  translation and coefficient normalization.
- **Deps:** `pyscipopt`, `itertools`, `collections`.

---

## 3. `scripts/` — Executable Drivers

All Python scripts can be run with `python misc/scripts/<name>.py [args]`.

### Generation & benchmarking shell drivers

#### [scripts/_lib.sh](scripts/_lib.sh)
Shared Bash helper library, sourced by per-family generation scripts.
Provides: `resolve_hues_root`, `cargo_build_at`, `run_if_missing`,
`run_with_base`, `convert_all`, `pad`. Not run directly.

#### [scripts/generate_all.sh](scripts/generate_all.sh)
Top-level generation orchestrator. Phase 1 runs raw instance generation
(`<repo>/scripts/generate.sh`); phase 2 runs HUBO encoding
(`<repo>/models/*/generate.sh`).
- **Env:** `PROBLEM_REPO=all|<name>` (default `all`), `PHASES=both|instances|models`.

#### [scripts/run_benchmarks.sh](scripts/run_benchmarks.sh)
Benchmark runner. Invokes `hues` with the configured solvers (bnb, sa,
tabu, …) on each instance under a time limit and aggregates results.
- **Env:** `PROBLEM_REPOS`, `TIME_LIMIT=30s`, `SOLVERS=bnb,sa,tabu`,
  `SEED=42`, `RESTARTS=5`.
- **Reads:** `instance_metrics.csv`; **needs:** a built `hues` binary.

#### [scripts/run_kernelization_scan.sh](scripts/run_kernelization_scan.sh)
Sweeps cumulative kernelization rule configs (`none`, `+dominance`,
`+roof_duality`, `+coupling`, `+sflip`) on representative instances per
family. Optionally detects permutation symmetry via `nauty`.
- **Writes:** `misc/metrics/kernelization_scan.csv`.
- **Env:** `HUES_BIN`, `SCIP_LIB_DIR`, `FAMILIES`, `INSTANCES_PER_FAMILY`,
  `OUT_CSV`, `KERN_MAX_ROUNDS`, `CONFIGS`, `DETECT_PERM_SYM`.

### Native HUBO solver drivers

All four drivers below share the same CLI:

```bash
python <driver>.py <file.hubo> \
    [--time-limit SEC] [--threads N] [--mip-gap GAP] \
    [--log FILE] [--sol FILE]
```

#### [scripts/gurobi_nl.py](scripts/gurobi_nl.py)
Solves a HUBO directly via Gurobi's general nonlinear constraint
(`gurobipy >= 12`). For SPIN input, substitutes `s_i = 2 x_i − 1`.
Builds `z = H(x)` and minimizes `z`. **Deps:** `gurobipy`, `lp_utils`.

#### [scripts/gurobi_nl_spin.py](scripts/gurobi_nl_spin.py)
Spin-native variant: continuous `s_i ∈ [-1, +1]` with quadratic equality
`s_i² = 1`. Falls back to `gurobi_nl.py` behavior for BIN inputs.

#### [scripts/scip_nl.py](scripts/scip_nl.py) / [scripts/scip_nl_spin.py](scripts/scip_nl_spin.py)
SCIP analogues using PySCIPOpt polynomial constraints.

#### [scripts/xpress_nl.py](scripts/xpress_nl.py) / [scripts/xpress_nl_spin.py](scripts/xpress_nl_spin.py)
FICO Xpress analogues (Python API). Spin variant automatically triggers
Xpress's global MINLP solver via the non-convex `s_i² = 1` constraint.
Both write Gurobi-format `.sol` files so downstream tooling can reuse the
parser.

### Metric collection and consolidation

#### [scripts/collect_metrics.py](scripts/collect_metrics.py)
Scans every `.hubo` under `models/{hubo,spin}/instances/` across all
problem repos and computes per-instance metrics via
`benchlib.hubo_metrics`. **Writes:** `misc/metrics/instance_metrics.csv`.
No CLI args.

#### [scripts/compute_bks.py](scripts/compute_bks.py)
Aggregates best-known solutions across all solver result directories.
Picks the minimum energy per instance from
`<repo>/results/<solver>/solutions/<instance>.sol`. **Writes:**
`misc/metrics/bks.csv`.

#### [scripts/consolidate_solutions.py](scripts/consolidate_solutions.py)
Promotes the best per-instance solver result into canonical HUBOLib
solution format (`.opt.sol` if proven optimal, otherwise `.bst.sol`) and
writes a per-family `README.md`. Dedupes instances preferring
`models/`-rooted copies.
- **Usage:** `python consolidate_solutions.py [--repo-root DIR] [--tol 1e-6]`
- **Deps:** `check_solution.py`, `lp_utils`.

#### [scripts/check_solution.py](scripts/check_solution.py)
Validates `.sol` files from all supported solvers. Evaluates the
polynomial at the assignment, checks against reported objectives within
`--tol`, and cross-validates optimal-marked claims across solvers.
- **Usage:** `python check_solution.py <path> [--hubo-root DIR] [--tol 1e-6]`

#### [scripts/enumerate_solutions.py](scripts/enumerate_solutions.py)
Exhaustive `2^n` enumeration of binary HUBO instances (`n ≤ 30`).
Identifies both global optima and 1-flip local optima by discrete partial
derivatives. States are encoded as `uint32` bitmasks.
- **Usage:** `python enumerate_solutions.py --hubo <file> --out <file.npz>
  [--batch-log2 N] [--tol FLOAT]`
- **Output:** `.npz` with global/local optima arrays and their energies.
- **Deps:** `numpy`, `lp_utils`.

### Result aggregation and scaling

#### [scripts/solver_results_summary.py](scripts/solver_results_summary.py)
Aggregates per-solver logs from `<repo>/results/<solver>/logs/` for all
known solvers (QBPP, HUES, SCIP, SCIP-spin, Gurobi, Gurobi-spin, Xpress,
Xpress-spin). Produces per-solver CSVs, scatter and cactus plots, and
LaTeX per-family tables.
- **Usage:** `python solver_results_summary.py [REPOS...] [--out DIR]
  [--plots-dir DIR] [--no-plot] [--no-bounds]`
- **Deps:** `plot_modules` subpackage.

#### [scripts/qbpp_log_summary.py](scripts/qbpp_log_summary.py)
**Deprecated.** Thin alias for `solver_results_summary.py`; prints a
deprecation warning and forwards.

#### [scripts/collect_heuristic_tts.py](scripts/collect_heuristic_tts.py)
Aggregates heuristic time-to-solution logs from
`<repo>/results/heuristics_tts/`. Computes per-seed hit probability
`P_hit`, Wilson 95 % lower bound, and `TTS_99` estimate. **Writes:**
`misc/metrics/heuristics_tts.csv`.

#### [scripts/collect_hues_scaling.py](scripts/collect_hues_scaling.py)
Processes HUES parallel-branch-and-bound scaling logs from
`misc/metrics/hues_scaling/logs/`. Computes per-instance speedup vs the
single-thread baseline.
- **Usage:** `python collect_hues_scaling.py [--log-dir DIR] [--out CSV]
  [--tables-dir DIR]`
- **Writes:** raw CSV + two LaTeX tables (wall clock + speedup).

#### [scripts/build_heuristic_tasklist.py](scripts/build_heuristic_tasklist.py)
Generates a SLURM tasklist for heuristic TTS experiments. Reads
`misc/metrics/bks.csv` and emits one row per (method × instance) covering
four methods (SA, Tabu, PT, ABS3).
**Writes:** `misc/metrics/heuristic_tasklist.tsv`.

#### [scripts/build_linearization_table.py](scripts/build_linearization_table.py)
Builds a LaTeX table showing problem-size blow-up under different solver
reformulations. Selects the largest `(p, n)` representative per family
and reports native HUBO sizes alongside post-presolve variable counts
for HUES, QBPP, Gurobi (quadratized), and SCIP (linearized).
**Writes:** `misc/tables/linearization_explosion.tex`.

### Plotting drivers

#### [scripts/plot_instances.py](scripts/plot_instances.py)
Master plotting suite. Generates six plot families (overview, benchmark
performance, UMAP landscape, Gurobi comparison, metrics heatmap, instance
pairplot) from instance metrics and solver results.
- **Usage:** `python plot_instances.py [--plots NAME ...] [--no-save]
  [--gurobi-log FILE]`
- **Deps:** `matplotlib`, `pandas`, `numpy`, `seaborn`, `umap-learn`,
  `scikit-learn`, optional `gurobi-logtools`.

#### [scripts/plot_kernelization_scan.py](scripts/plot_kernelization_scan.py)
Summarizes `misc/metrics/kernelization_scan.csv` (produced by
`run_kernelization_scan.sh`). Emits Markdown tables under `misc/tables/`
and PNG/PDF plots under `misc/plots/kernelization/`. No CLI args.

---

## 4. `scripts/plot_modules/` — Plotting Subpackage

Used by [scripts/plot_instances.py](scripts/plot_instances.py) and
[scripts/solver_results_summary.py](scripts/solver_results_summary.py).

### [plot_modules/__init__.py](scripts/plot_modules/__init__.py)
Re-exports the public `plot_*` entry points.

### [plot_modules/common.py](scripts/plot_modules/common.py)
Shared constants and styling utilities for every plot module. Provides
path constants (`METRICS_CSV`, `BENCHMARK_CSV`, `OUT_DIR`), TeX style via
`set_tex_style()`, family-based color palettes, log-scale clipping
helpers.

### [plot_modules/hubo.py](scripts/plot_modules/hubo.py)
Core HUBO instance parsing and solution evaluation library used by the
plot suite. Public functions: `parse_hubo`, `eval_objective`,
`sample_solutions`, `enumerate_objectives_chunked` (memory-efficient
enumeration for `n ≤ 30`), `find_local_minima`. Supports SPIN/BIN/HUBO
variable types and high-degree objectives.

### [plot_modules/overview.py](scripts/plot_modules/overview.py)
Four-panel instance library overview: size vs density, size vs terms
(log-log), degree-distribution violin plots, coefficient-range spread.
- **Public:** `plot_instance_overview()` → list of 4 figures.
- **Output:** PDFs `01a_*` … `01d_*` under `OUT_DIR`.

### [plot_modules/benchmark.py](scripts/plot_modules/benchmark.py)
Three-panel benchmark plot (solve time vs problem size, optimality rates
by family, gap vs density for time-limited runs).
- **Public:** `plot_benchmark_performance()`.
- **Output:** `OUT_DIR/02_benchmark_performance.pdf`.

### [plot_modules/gurobi_comparison.py](scripts/plot_modules/gurobi_comparison.py)
Parses Gurobi logs (via optional `gurobi-logtools`) to produce a 3-panel
convergence plot (incumbent trajectory, MIP gap vs time, Gurobi vs BnB
runtime).
- **Public:** `plot_gurobi_comparison()`.
- **Output:** `OUT_DIR/04_gurobi_comparison.pdf`.

### [plot_modules/metrics_heatmap.py](scripts/plot_modules/metrics_heatmap.py)
Pearson correlation heatmap of numeric instance metrics.
- **Public:** `plot_metrics_heatmap()`.
- **Output:** `OUT_DIR/05_metrics_heatmap.pdf`.

### [plot_modules/pairplot.py](scripts/plot_modules/pairplot.py)
Seaborn pairplot of `n_vars`, `n_terms`, `max_degree`, `density`,
`coeff_mean_abs`, colored by problem family.
- **Public:** `plot_instance_pairplot()`.
- **Output:** `OUT_DIR/06_instance_pairplot.pdf`.

### [plot_modules/umap_landscape.py](scripts/plot_modules/umap_landscape.py)
UMAP 2-D embedding of an instance's solution space, plus objective
histogram and pairwise coupling heatmap.
- **Public:** `plot_umap_landscape()`, `plot_umap_per_class()`,
  `list_selected_instances()`.
- **Sampling:** chunked enumeration (`n ≤ 30`) or random sampling.
- **Output:** `OUT_DIR/instance_overview/03_umap_*.pdf`.
- **Deps:** `umap-learn`, `numpy`, `matplotlib`.

### Solver-result modules

#### [plot_modules/solver_shared.py](scripts/plot_modules/solver_shared.py)
Shared constants and utilities for every solver plot/table module:
`SOLVER_ORDER`, `SOLVER_COLORS`, `SOLVER_LINESTYLES`, helpers
(`degree_marker`, `solved_mask`, `row_gap_pct`), family labels/parsers
for LaTeX, instance metrics loader. Also re-exports
`set_tex_style()`.

#### [plot_modules/solver_logs.py](scripts/plot_modules/solver_logs.py)
Log collection driver. Public functions: `discover_repos`,
`collect_qbpp`, `collect_hues`, `collect_scip`, `collect_gurobi`, …
Returns DataFrames with canonical schema (`instance`, `problem_repo`,
`wall_time_s`, `tts_s`, `status`, `incumbent`, `best_bound`).

#### [plot_modules/solver_runtime_plots.py](scripts/plot_modules/solver_runtime_plots.py)
Runtime and gap scatter plots comparing solver pairs. Public:
`plot_runtime_scatter`, `plot_runtime_scatter_by_family`,
`plot_gap_scatter`, `plot_best_bound_scatter`. Markers shaped by
polynomial degree, colored by `n_vars` (or family).

#### [plot_modules/solver_bounds_plots.py](scripts/plot_modules/solver_bounds_plots.py)
Per-instance bound-evolution plots (incumbent solid + best-bound dashed)
with shaded optimality gap, plus per-family grid overviews.
- **Public:** `plot_bounds_evolution()`.
- **Output:** `<out_dir>/<family>/<instance>.pdf` and
  `<out_dir>/grid_<family>.pdf`.

#### [plot_modules/solver_cactus_plots.py](scripts/plot_modules/solver_cactus_plots.py)
Cactus plots showing cumulative instances solved over time.
- **Public:** `plot_cactus_per_family()`, `plot_cactus_overall()`.
- **Output:** `<out_dir>/cactus_<family>.pdf` and
  `<out_dir>/<out_name>.pdf`.

#### [plot_modules/solver_tables.py](scripts/plot_modules/solver_tables.py)
Generates per-family LaTeX result tables (runtime + objective).
Highlights best objective and fastest TTS in bold.
- **Public:** `write_latex_tables_per_family()` → `.tex` files ready for
  `\input{...}` in papers.

---

## 5. Typical Workflows

1. **Generate instances:** `bash misc/scripts/generate_all.sh`
2. **Collect metrics:** `python misc/scripts/collect_metrics.py`
3. **Run benchmarks:** `bash misc/scripts/run_benchmarks.sh`
4. **Solve with MIP/MINLP baselines:**
   `python misc/scripts/{gurobi,scip,xpress}_nl[_spin].py <inst.hubo> …`
5. **Aggregate solver results:**
   `python misc/scripts/solver_results_summary.py`
6. **Consolidate best-known solutions:**
   `python misc/scripts/compute_bks.py && python misc/scripts/consolidate_solutions.py`
7. **Plot everything:** `python misc/scripts/plot_instances.py`

See [PACE_CONVERSION_SETUP.md](PACE_CONVERSION_SETUP.md) for PACE 2025
(Hitting Set / Dominating Set) instance conversion details.
