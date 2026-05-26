# HUSO Model: Mixed-Degree Spin Glass with Cauchy Couplings

## Problem

A spin glass with heterogeneous term arities and heavy-tailed couplings:

    H(s) = Σ_T J_T · Π_{i∈T} s_i,   s_i ∈ {-1,+1}
    |T| ~ Uniform{k_min, ..., k_max}
    J_T ~ Cauchy(loc, scale), rejected if |J_T| > trunc

## Parameters

| Parameter | Meaning |
|-----------|---------|
| n         | Number of spin variables |
| m         | Number of interaction terms (capped at Σ_k C(n,k)) |
| k_min     | Minimum term arity |
| k_max     | Maximum term arity |
| loc       | Cauchy location $\mu$ (default 0) |
| scale     | Cauchy scale $\gamma$ (default 1) |
| trunc     | Truncation bound (default 100, samples outside are rejected) |
| seed      | RNG seed |

## Encoding

Each raw coupling is emitted as a HUBO term with coefficient = J_T (no
sign flip — the Cauchy distribution is symmetric about its location, so
the sign is already absorbed into the sampled value). The resulting
model uses spin variables ($s_i \in \{-1, +1\}$, VAR_TYPE=SPIN).

## Generation

```
cargo run --release -- <n> <m> <k_min> <k_max> [output.cspin] [seed] [loc] [scale] [trunc]
cargo run --release -- 30 60 1 3
cargo run --release -- 50 100 2 4 cauchy_n50.cspin 7 0 1 100
```

## Instance Naming

`cauchy_spin_n<N>_m<M>_k<KMIN>-<KMAX>_s<SEED>.hubo`
