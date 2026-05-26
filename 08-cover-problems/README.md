# 05-cover-problems: Hitting Set

## Problem Description

Given a hypergraph (universe V, hyperedges E), find a minimum subset
H ⊆ V ("hitting set") that intersects every hyperedge:

$$\min \sum_{v \in V} x_v \quad \text{s.t.} \quad \forall e \in E: \sum_{v \in e} x_v \geq 1, \quad x_v \in \{0,1\}$$

**HUBO encoding:**

$$H(x) = \sum_v x_v + P \sum_{e \in E} \prod_{v \in e} (1 - x_v)$$

Penalty term $\prod_{v\in e}(1-x_v)$ equals 1 iff every vertex in $e$ is unchosen.
Penalty $P = n+1$.

## Instance Source

16 private exact instances from the PACE 2025 competition (first 16 by ID,
out of a larger set filtered to):
- **n ≤ 500** vertices
- **max hyperedge degree ≤ 10** (controls HUBO term degree)

Source: https://github.com/MarioGrobler/PACE2025-instances

## Directory Structure

```
instances/          raw .hgr files (PACE 2025 hypergraph format)
models/
  hubo/
    hs.rs           Hitting Set converter (Rust/hues)
    description.md  encoding details
    convert_all.sh  batch converter
    instances/      converted .hubo files
scripts/
  generate.sh
```

## Input Format (.hgr)

```
c comment lines start with 'c'
p hs <n_vertices> <n_sets>
1 2 3       (hyperedge: vertices 1, 2, 3)
2 4 5
```

## Generation / Conversion

```bash
./scripts/generate.sh [/path/to/hues]
```

Or directly:
```bash
cargo run --example hs -- instances/private_exact_002.hgr \
    models/hubo/instances/private_exact_002.hubo

bash models/hubo/convert_all.sh /path/to/hues
```

## References

- PACE 2025: https://pacechallenge.org/2025/
- Instances: https://github.com/MarioGrobler/PACE2025-instances
