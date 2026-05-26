# 02-densest-subhypergraph: Densest Subhypergraph

## Problem Description

Given a k-uniform hypergraph H=(V,E) and a target size t, find a subset
S ⊆ V of exactly t vertices that maximises the number of hyperedges fully
contained in S:

$$\max_{S \subseteq V, |S|=t} |\{e \in E : e \subseteq S\}|$$

This is the **t-densest subhypergraph** problem. It generalises the densest
subgraph problem (k=2) to higher-order interactions. The problem is NP-hard
for k ≥ 2 with any fixed t.

**Key property**: the HUBO degree equals the hyperedge order k. By choosing
different values of k, we directly control the interaction degree of the
benchmark, making this family ideal for studying how solver performance scales
with polynomial degree.

## Mathematical Formulation

Variables: x_v ∈ {0,1} for each vertex v ∈ V.

$$\min H(x) = -\sum_{e \in E} \prod_{v \in e} x_v + P \left(\sum_{v \in V} x_v - t\right)^2$$

The first term rewards selecting complete hyperedges; the second enforces
the size constraint. Penalty $P = |E| + 1$.

### Degree decomposition

- Objective (hyperedge products): degree **k**
- Size constraint: degree **2** (quadratic)

## Directory Structure

```
instances/           raw hypergraphs (.hgr)
models/
  hubo/
    densest_subhypergraph.rs   Rust/hues generator + converter
    description.md
    instances/                 HUBO instances (.hubo)
scripts/
  generate.sh
```

## Generation

```bash
./scripts/generate.sh [/path/to/hues]
```

Or directly:
```bash
cargo run --example densest_subhypergraph -- 20 40 3 10
#   n=20 vertices, m=40 hyperedges, k=3-uniform, target_size=10
```

## Instance Naming

`densest_n<N>_m<M>_k<K>_t<T>.{hgr,hubo}`

| Field | Meaning |
|-------|---------|
| N     | Number of vertices |
| M     | Number of hyperedges |
| K     | Hyperedge order (= HUBO degree) |
| T     | Target subgraph size |

## References

- Charikar, M. (2000). "Greedy approximation algorithms for finding dense components."
- Tsourakakis, C. (2015). "The k-clique densest subgraph problem."
