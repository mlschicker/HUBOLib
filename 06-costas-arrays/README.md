# 01-costas-arrays: Costas Arrays

## Problem Description

A **Costas array** of order n is an n×n permutation matrix in which all
(n choose 2) displacement vectors between pairs of 1s are distinct. Equivalently,
if the permutation is viewed as a sequence p_1,...,p_n, then all difference
sequences p_{i+r} − p_i (for fixed lag r) are permutations of distinct values.

Costas arrays are important in SONAR and radar waveform design, where they
guarantee that the ambiguity function has exactly one peak per lag.

Finding a Costas array of order n is NP-hard in general. For small n (up to 29)
exhaustive search has determined all Costas arrays; for n ≥ 30 the question
is open. This makes Costas arrays an excellent HUBO benchmark: the problem is
a pure feasibility problem with a known structure, tight optima, and rapidly
increasing difficulty.

## Mathematical Formulation

Variables: x[i][j] ∈ {0,1} for i,j ∈ {0,...,n-1}.  x[i][j]=1 means
the permutation maps row i to column j.

Constraints (encoded as penalties):

1. **Row uniqueness**: each row has exactly one 1.
2. **Column uniqueness**: each column has exactly one 1.
3. **Costas property**: for each lag r ∈ {1,...,n-1} and displacement d ≠ 0,
   at most one pair of 1s has displacement (r, d).

### HUBO Encoding

$$H(x) = P \sum_{i} \left(\sum_j x_{ij} - 1\right)^2 + P \sum_{j} \left(\sum_i x_{ij} - 1\right)^2 + P \sum_{r,d} \sum_{(i_1,j_1) < (i_2,j_2)} x_{i_1 j_1} x_{i_1+r,j_1+d} x_{i_2 j_2} x_{i_2+r,j_2+d}$$

with penalty $P = n^3 + 1$. Degree: **4** (quartic). At $H=0$ the solution
is a valid Costas array.

## Directory Structure

```
instances/          raw HUBO instances (costas_n<N>.hubo)
models/
  hubo/
    costas.rs       Rust/hues generator
    description.md  encoding details
scripts/
  generate.sh       generation wrapper
```

## Generation

```bash
./scripts/generate.sh [/path/to/hues]
```

Or directly:
```bash
cargo run --example costas -- 8 instances/costas_n8.hubo
```

## Instance Naming

`costas_n<N>.hubo` — N is the array order.

## References

- Costas, J.P. (1984). "A study of a class of detection waveforms having
  nearly ideal range-Doppler ambiguity properties."
- Drakakis, K. (2006). "A review of Costas arrays." Journal of Applied Mathematics.
