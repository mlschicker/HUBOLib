# HUSO Model: p-Spin Spin Glass

## Problem

The p-spin model generates random polynomial optimization problems where
every interaction term has exactly degree p. It is a canonical statistical
physics benchmark exhibiting sharp phase transitions, a glass phase, and
exponentially many local minima.

    H(s) = Σ_{i_1 < ... < i_p} J_{i_1,...,i_p} · Π_{j=1}^p s_{i_j},   s_i ∈ {-1,+1}

Couplings J are drawn uniformly from [-10, 10] (Gaussian in the thermodynamic
limit gives equivalent phase behaviour for random instances).

## Common variants

| p | Name         | Hardness / notes |
|---|--------------|------------------|
| 2 | Ising        | NP-hard; mean-field solvable |
| 3 | cubic p-spin | Glass transition at finite α |
| 4 | quartic      | Stronger glass; harder for local search |
| ≥5 | high-order  | Increasingly structured landscape |

## Generation

```
cargo run --example pspin -- <n_vars> <p_order> [n_terms] [output.hubo] [seed]
cargo run --example pspin -- 20 3
cargo run --example pspin -- 30 3 100 pspin_30_3.hubo 42
```

## Instance naming

`pspin_n<N>_p<P>_<density>.hubo`  
where density is `sparse` (≈15% of C(n,p)) or `dense` (≈50%).
