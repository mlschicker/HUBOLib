# HUBOLib — HUBO/HUSO Benchmark Suite

Companion to [`hues`](../hues). HUBOLib bundles a reproducible benchmark
suite of higher-order pseudo-Boolean (HUBO) and higher-order spin (HUSO)
instances along with the scripts that produce, solve, and analyse them.

The pipeline is two-phase per problem family:

1. **Raw instance generation** (`scripts/`): produces problem-native text
   files describing the underlying combinatorial data — sampled couplings,
   clauses, hypergraph edges, sequence lengths, …
2. **Model encoding** (`models/<encoding>/`): consumes those raw files and
   emits a HUBO/HUSO polynomial in the chosen encoding (binary or spin).

Each phase is its own small rust Cargo project; bash drivers in
`scripts/generate.sh` and `models/<encoding>/generate.sh` build and invoke
the corresponding binary.

## Problem Families

| #   | Directory                                              | Raw ext           | Encoding    | Random?                        | Count |
| --- | ------------------------------------------------------ | ----------------- | ----------- | ------------------------------ | ----- |
| 01  | [`01-p-spin`](01-p-spin)                               | `.pspin`          | spin        | Gaussian J ∼ N(0,1)            | 32    |
| 02  | [`02-labs-golay`](02-labs-golay)                       | `.labs`,`.golay`  | spin        | deterministic                  | 26    |
| 03  | [`03-max-xor-sat`](03-max-xor-sat)                     | `.xorsat`         | spin        | random ±1 clauses              | 42    |
| 04  | [`04-mixed-spin-cauchy`](04-mixed-spin-cauchy)         | `.cspin`          | spin        | mixed-degree, Cauchy couplings | 16    |
| 05  | [`05-sourlas-codes`](05-sourlas-codes)                 | `.sourlas`        | spin        | planted + BSC noise            | 32    |
| 06  | [`06-costas-arrays`](06-costas-arrays)                 | `.costas`         | binary HUBO | deterministic                  | 6     |
| 07  | [`07-densest-subhypergraph`](07-densest-subhypergraph) | `.hgr`            | binary HUBO | random k-uniform hypergraph    | 16    |
| 08  | [`08-cover-problems`](08-cover-problems)               | `.hgr` (external) | binary HUBO | PACE 2025 inputs               | 16    |
| 09  | [`09-random-hubo`](09-random-hubo)                     | `.rhubo`          | binary HUBO | uniform [-10,10] coeffs        | 16    |

See each family's own `README.md` for the mathematical formulation, encoding
details, and grid parameters.

## Per-Family Layout

```text
0X-NAME/
  scripts/
    generate.sh                       # phase-1 driver
    <name>_gen/                       # self-contained Cargo project (raw generator)
      Cargo.toml
      src/main.rs
  instances/
    <name>_<params>.<raw_ext>         # raw outputs of phase 1

  models/
    <encoding>/                       # e.g. "spin" or "hubo"
      generate.sh                     # phase-2 driver
      <name>_to_hubo/                 # self-contained Cargo project (converter)
        Cargo.toml
        src/main.rs
      instances/
        <name>_<params>.hubo          # polynomial encoding produced from raw

  results/                            # solver outputs (gurobi/scip/qbpp/hues)
  README.md
```

Every Cargo project under `scripts/` and `models/<encoding>/` is **self-
contained** — its own `Cargo.toml` and `target/`. Raw generators have only
`rand`(+`rand_distr`) as dependencies; converters depend on hues via a
relative path:

```toml
hues = { path = "../../../../../hues" }   # from models/<enc>/<name>_to_hubo/
```

This isolation means a family can be re-built or vendored independently.

## Generating Instances

```bash
# Everything, both phases:
./misc/scripts/generate_all.sh

# Single family:
./01-p-spin/scripts/generate.sh             # phase 1
./01-p-spin/models/spin/generate.sh         # phase 2

# Filter via the driver:
PROBLEM_REPO=03-max-xor-sat ./misc/scripts/generate_all.sh
PROBLEM_REPO=01-p-spin,04-mixed-spin-cauchy ./misc/scripts/generate_all.sh

# Only one phase:
PHASES=instances ./misc/scripts/generate_all.sh
PHASES=models    ./misc/scripts/generate_all.sh
```

All randomised generators use `rand::rngs::StdRng::seed_from_u64`. Same seed
→ byte-identical raw file → byte-identical `.hubo`. Existing outputs are
skipped — delete the file to regenerate it.

`misc/scripts/_lib.sh` provides the shared bash helpers (`cargo_build_at`,
`run_if_missing`, `convert_all`, `pad`).

## Raw Formats

All formats are plain text. Header line is `<PROBLEM_NAME> <version>`,
followed by `<KEY> <VALUE>` parameter lines, then a body section opened by
a section marker (`TERMS`, `CLAUSES`, `COUPLINGS`, …). Body lines start
with sorted variable indices followed by a value:

```text
PSPIN 1
N 30
P 3
M 90
SEED 1
COUPLING_DIST N(0,1)
TERMS 90
1 4 17  0.821
2 7 22 -0.413
...
```

Exceptions:

- **02-labs-golay, 06-costas-arrays**: deterministic — raw is just one
  parameter line (`L 20`, `N 8`). The converter computes the full
  polynomial.
- **07-densest-subhypergraph**: raw is a `.hgr` hypergraph file
  (`p dsg <n> <m> <k>` header plus 1-based edge lines). The HUBO target
  size t is encoded in the filename (`densest_..._t<NN>.hgr`).
- **08-cover-problems**: raw is the PACE 2025 `.hgr` format
  (`p hs <n> <m>` plus 1-based set lines). Not generated locally —
  inputs are staged externally.

## Solving Instances

`run_<solver>.sh` are slurm array submitters that solve every `*.hubo`
under `$HUBO_DIR`:

```bash
HUBO_DIR=./01-p-spin/models/spin/instances OUT_DIR=./01-p-spin/results/gurobi \
    sbatch --array=0-31 --job-name=01-gurobi ./run_gurobi.sh

HUBO_DIR=./03-max-xor-sat/models/spin/instances OUT_DIR=./03-max-xor-sat/results/scip \
    sbatch --array=0-41 --job-name=03-scip  ./run_scip.sh
```

[`submit_slurm.sh`](submit_slurm.sh) contains pre-baked invocations for
every family × solver (gurobi, scip, qbpp, hues).

| variable     | meaning                                        | default               |
| ------------ | ---------------------------------------------- | --------------------- |
| `HUBO_DIR`   | directory of `*.hubo` files                    | `./instances`         |
| `OUT_DIR`    | output root (creates `solutions/` and `logs/`) | `./results`           |
| `TIME_LIMIT` | per-instance wall-clock seconds                | 1800                  |
| `THREADS`    | thread count (-1 = solver decides)             | `$SLURM_CPUS_ON_NODE` |

## Metrics & Plots

```bash
python3 ./misc/scripts/collect_metrics.py   # → misc/metrics/instance_metrics.csv
```

Per-solver CSVs (`gurobi_results.csv`, `scip_results.csv`,
`qbpp_results.csv`, `hues_results.csv`) live in `misc/metrics/`. Plotting
modules in [`misc/scripts/plot_modules`](misc/scripts/plot_modules) and
[`misc/scripts/plot_instances.py`](misc/scripts/plot_instances.py) produce
the cactus and bound plots in [`misc/plots`](misc/plots).

## hues Dependency

The polynomial-building converters depend on hues via a relative path
(`../../../../../hues` from each `<name>_to_hubo/Cargo.toml`).
Required crates:

```toml
rand        = "0.10.1"
rand_distr  = "0.6.0"   # Gaussian sampling for p-spin
```

`rand_xoshiro` is no longer used in instance generation; it remains in
hues itself only for solver-side parallel tempering.

## Repository Layout

```text
HUBOLib/
  0X-NAME/                            # one per problem family (see table)
  misc/
    scripts/
      generate_all.sh                 # 2-phase driver
      _lib.sh                         # shared bash helpers
      collect_metrics.py
      gurobi_nl.py / scip_nl.py       # per-instance solver wrappers
      solver_results_summary.py       # aggregate every solver into CSVs/plots/tables
      check_solution.py
      plot_instances.py, plot_modules/  # solver_*.py modules live under plot_modules/
    benchlib/                         # python helpers (catalog, metrics, logs)
    metrics/                          # *.csv outputs
    plots/                            # cactus + bound plots
    lib/, tables/                     # auxiliary analysis assets
  run_gurobi.sh  run_scip.sh  run_qbpp.sh  run_hues.sh
  submit_slurm.sh                     # pre-baked sbatch invocations
  README.md
```

## References

- **hues**: HUBO modelling, solving, and bounds ([`hues`](https://github.com/mlschicker/hues))
- **PACE 2025**: Hitting Set challenge — source for `08-cover-problems`
- **HUBO/HUSO format**: [`FILE_FORMAT.md`](./FILE_FORMAT.md)
