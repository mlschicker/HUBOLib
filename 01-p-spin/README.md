# 06-p-spin: p-Spin Spin Glass Model

## Problem Description

The p-spin spin glass model is a canonical statistical physics benchmark for
higher-order polynomial optimization over spin variables. It generalises the
Ising model ($p=2$) to k-body interactions, producing a rugged energy
landscape with exponentially many local minima and glass-phase behaviour.

$$H(s) = \sum_{i_1 < i_2 < \cdots < i_p} J_{i_1,\ldots,i_p} \prod_{j=1}^p s_{i_j}, \quad s_i \in \{-1,+1\}$$

Couplings $J$ are i.i.d. standard Gaussian, $J \sim \mathcal{N}(0, 1)$,
matching the convention used in the p-spin spin glass literature.
The model interpolates between ordered and disordered phases as $p$ increases,
with hardness growing sharply at $p \geq 3$.

## HUSO Encoding

Spin variables $s_i \in \{-1,+1\}$ are used directly (VAR_TYPE=SPIN in
the HUBO format). The mapping to binary is $x_i = (1 - s_i)/2$ if needed.

## Directory Structure

```
models/
  spin/
    instances/      HUSO instances (.hubo, VAR_TYPE=SPIN)
    pspin.rs        Rust/hues generator
    description.md
scripts/
  generate.sh
```

## Instance Grid

Instances cover p ∈ {3, 4, 5, 6} on the uniform grid n ∈ {25, 30, 35, 40, 45, 50, 55, 60}.
Number of terms is m = 3·n, so 8 instances per p value (32 total).

## Generation

```bash
./scripts/generate.sh [/path/to/hues]
```

Or directly:
```bash
cargo run --example pspin -- <n_vars> <p_order> [n_terms] [output.hubo] [seed]
cargo run --example pspin -- 20 3
cargo run --example pspin -- 30 3 100 pspin_n30_p3.hubo 42
```

## Instance Naming

`pspin_n<N>_p<P>_m<M>_s<S>.hubo`

## References

- Parisi, G. (1979). "Infinite number of order parameters for spin-glasses."
- Derrida, B. (1981). "Random-energy model: An exactly solvable model of disordered systems."
- Gardner, E. (1985). "Spin glasses with p-spin interactions."
