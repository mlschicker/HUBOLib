# 08-max-xor-sat: Max-XOR-k-SAT

## Problem Description

**Max-XOR-k-SAT** is a Boolean optimization problem: given n spin variables
and m random k-ary XOR clauses, find an assignment maximising the number
of satisfied clauses.

Each clause specifies k variables and a target parity $b_c \in \{0,1\}$:

$$\text{Clause } c \text{ satisfied} \iff \bigoplus_{j=1}^k x_{i_j} = b_c$$

With random parities, the clauses are individually satisfiable but conflict
in aggregate, creating **balanced frustration**: any assignment satisfies
roughly half the clauses, and the optimum is close to m.

## HUSO Formulation

Using spin variables $s_i = 1 - 2x_i \in \{-1,+1\}$:

$$H(s) = -\sum_c b_c \cdot \prod_{j \in c} s_j, \quad b_c \in \{-1,+1\}$$

The ground state energy $H^* = -(m - \text{unsat}^*)/2$ directly encodes the
number of unsatisfied clauses. Coefficients are exactly $\pm 1/2$,
distinguishing this from Gaussian p-spin.

## Hardness

Near the satisfiability threshold $\alpha^* = m/n$, XOR-SAT instances are
hardest. For k=2: $\alpha^* = 1$ (related to random graph connectivity);
for k ≥ 3: $\alpha^*$ is determined by the random XOR linear system over GF(2).

## Directory Structure

```
instances/          HUSO instances (.hubo, VAR_TYPE=SPIN)
models/
  spin/
    max_xor_sat.rs  Rust/hues generator
    description.md
scripts/
  generate.sh
```

## Instance Grid

Uniform grid: n ∈ {30, 35, 40, 45, 50, 55, 60}, k ∈ {4, 5, 6}.
Each (n, k) gets a sparse (m = n, α = 1) and a dense (m = 4n, α = 4) instance — 42 total.

## Generation

```bash
./scripts/generate.sh [/path/to/hues]
```

Or directly:
```bash
cargo run --example max_xor_sat -- 20 60 3
#   n=20, m=60 clauses, k=3 (clause-to-variable ratio α=3.0)

cargo run --example max_xor_sat -- 30 90 4 max_xor_n30_m90_k4.hubo 42
```

## Instance Naming

`max_xor_n<N>_m<M>_k<K>_s<SEED>.hubo`

## References

- Creignou, N. & Daude, H. (1999). "Satisfiability threshold for random XOR-CNF formulas."
- Mézard, M., Montanari, A. (2009). "Information, Physics, and Computation." Ch. 18.
