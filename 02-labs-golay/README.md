# 07-labs-golay: LABS and Golay Sequences

## Problem Descriptions

Two related sequence optimization problems with long-range autocorrelation
structure. Both are degree-4 HUSO problems with tight optima, providing
precise benchmarks for evaluating solver quality.

---

### LABS (Low Autocorrelation Binary Sequences)

Find a binary sequence $s_0,...,s_{L-1}$ with $s_i \in \{-1,+1\}$ minimising
the sum of squared aperiodic autocorrelations:

$$E(s) = \sum_{r=1}^{L-1} C(r)^2, \quad C(r) = \sum_{i=0}^{L-1-r} s_i \cdot s_{i+r}$$

The optimal value is believed to be $E^* \approx 0.12 \cdot L^2$ for large $L$.
Finding near-optimal sequences is extremely hard even for moderate $L$,
making LABS a tight benchmark with no trivial solutions.

**Instances**: $L \in \{10, 15, 20, 25, 30, 35, 40, 45, 50\}$

---

### Golay Complementary Pairs

Find a pair $(a, b)$ of binary sequences of length $L$ with $s_i \in \{-1,+1\}$
satisfying:

$$C_a(r) + C_b(r) = 0 \quad \text{for } r = 1, ..., L-1$$

HUSO formulation: minimise $H(a,b) = \sum_{r=1}^{L-1} (C_a(r) + C_b(r))^2$.
At $H=0$ the pair is a valid Golay pair. Golay pairs are known to exist for
$L = 2^a \cdot 10^b \cdot 26^c$, so instances at powers of 2 have confirmed
optimal value $H^*=0$.

**Instances**: $L \in \{4, 8, 16, 32\}$ (confirmed Golay lengths)

---

## HUSO Encoding

Both problems use spin variables $s_i \in \{-1, +1\}$ directly.
Expanding the squared autocorrelations yields degree-4 interactions.
For spin variables, $s_i^2 = 1$ (constant), so duplicate variable indices
in products reduce degree appropriately.

## Directory Structure

```
instances/
  labs/             LABS HUSO instances (labs_L<N>.hubo)
  golay/            Golay pair HUSO instances (golay_L<N>.hubo)
models/
  spin/
    labs.rs         Rust/hues LABS generator
    golay.rs        Rust/hues Golay pair generator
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
# LABS
cargo run --example labs -- 20 instances/labs/labs_L20.hubo

# Golay pair
cargo run --example golay -- 8 instances/golay/golay_L8.hubo
```

## Instance Naming

- `labs_L<N>.hubo` — LABS sequence of length N
- `golay_L<N>.hubo` — Golay pair of length N (2N spin variables total)

## References

- Bernasconi, J. (1987). "Low autocorrelation binary sequences: statistical mechanics and configuration space analysis."
- Golay, M.J.E. (1961). "Complementary series." IRE Trans. Inform. Theory.
- Jedwab, J. (2007). "What can be used instead of a Barker sequence?"
