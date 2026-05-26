# 04-mixed-spin-cauchy: Mixed-Degree Spin Glass with Cauchy Couplings

## Problem Description

A spin-glass benchmark where each Hamiltonian term has a randomly drawn
arity within a configurable range $[k_{\min}, k_{\max}]$, and the
coupling constants are drawn from a heavy-tailed Cauchy distribution:

$$H(s) = \sum_T J_T \prod_{i \in T} s_i, \quad s_i \in \{-1,+1\}, \quad J_T \sim \mathrm{Cauchy}(\mu, \gamma)\,\big|_{|J_T| \le \tau}$$

Per-term arity $|T|$ is drawn uniformly from the integer range
$[k_{\min}, k_{\max}]$. Coupling constants follow a Cauchy distribution
with location $\mu$ and scale $\gamma$, truncated by rejection to
$[-\tau, \tau]$ to keep coefficients numerically manageable.

**Why mixed degree?** Real-world HUBO instances are rarely uniform in
arity. Mixing degrees within an instance probes whether a solver's
hardness depends on the *maximum* degree or the *average* degree, and
isolates the effect of heterogeneous term structure.

**Why Cauchy?** Cauchy is heavy-tailed (undefined variance), so a small
number of terms tends to dominate the energy landscape. This creates a
qualitatively different difficulty profile from the Gaussian (01-p-spin)
or uniform (09-random-hubo) families.

## Comparison with Other Spin Benchmarks

| Family                     | Degree         | Coupling distribution        |
|----------------------------|----------------|------------------------------|
| 01-p-spin                  | fixed $p$      | Gaussian $\mathcal{N}(0,1)$ |
| **04-mixed-spin-cauchy**   | **range $[k_{\min},k_{\max}]$** | **Cauchy (truncated)** |
| 09-random-hubo             | fixed $k$      | uniform $[-10, 10]$          |

## Directory Structure

```
instances/                 RAW .cspin files
models/
  spin/
    cauchy_spin_to_hubo/   Rust converter (.cspin → .hubo)
    generate.sh
    instances/             HUSO .hubo files (VAR_TYPE=SPIN)
    description.md
scripts/
  cauchy_spin_gen/         Rust raw-instance generator
  generate.sh
```

## Instance Grid

Four degree ranges, each with $n \in \{30, 40, 50, 60\}$ and $m = 4n$ — 16 total.

| Range $[k_{\min},k_{\max}]$ | Seeds  |
|-----------------------------|--------|
| $[1, 3]$                    | 1–4    |
| $[2, 4]$                    | 5–8    |
| $[3, 5]$                    | 9–12   |
| $[4, 6]$                    | 13–16  |

## Generation

```bash
./scripts/generate.sh          # phase 1: raw .cspin
./models/spin/generate.sh      # phase 2: .hubo
```

Or directly:

```bash
cauchy_spin_gen <n> <m> <k_min> <k_max> [output.cspin] [seed] [loc] [scale] [trunc]
# defaults: seed=42, loc=0, scale=1, trunc=100
```

## Instance Naming

`cauchy_spin_n<N>_m<M>_k<KMIN>-<KMAX>_s<SEED>.cspin` (raw)
`cauchy_spin_n<N>_m<M>_k<KMIN>-<KMAX>_s<SEED>.hubo`  (HUSO encoding)
