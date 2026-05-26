# 04-random-hubo: Random Degree-k HUBO

## Problem Description

A synthetic binary HUBO benchmark where n, m (term count), and k (degree)
are controlled independently. Coefficients are drawn uniformly from
[-coeff_max, coeff_max].

$$f(x) = \sum_{T \in \mathcal{T}} J_T \prod_{i \in T} x_i, \quad x_i \in \{0,1\}$$

where $\mathcal{T}$ is a set of m randomly chosen k-subsets of $\{0,...,n-1\}$
and $J_T \sim \text{Uniform}[-\text{coeff\_max}, \text{coeff\_max}]$.

**Key property**: density and degree are independently controllable.
Holding n and k fixed while varying m sweeps the density axis; holding n
and m fixed while varying k sweeps the degree axis. This makes the family
ideal for studying the separate contributions of these factors to solver
hardness.

## Directory Structure

```
instances/          HUBO instances (.hubo)
models/
  hubo/
    random_hubo.rs  Rust/hues generator
    description.md
scripts/
  generate.sh
```

## Generation

```bash
./scripts/generate.sh [/path/to/hues]
```

Or directly:
```bash
cargo run --example random_hubo -- 20 60 3
#   n=20, m=60 terms, k=3 (cubic)

cargo run --example random_hubo -- 50 200 4 random_hubo_n50.hubo 42
#   n=50, m=200, k=4, output file, seed
```

## Instance Grid

Uniform grid: n ∈ {30, 40, 50, 60}, k ∈ {2, 3, 4, 5}, m = 2n — 16 total.

## Instance Naming

`random_hubo_n<N>_m<M>_k<K>_s<SEED>.hubo`
