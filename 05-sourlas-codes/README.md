# 10-sourlas-codes: Sourlas Error-Correcting Codes

## Problem Description

Sourlas codes [Sourlas, *Europhys. Lett.* 9, 315 (1989)] are sparse, dense-graph
error-correcting codes whose maximum-likelihood (ML) decoding maps exactly onto
the ground-state problem of a **planted K-spin glass with ±1 couplings**. They
are the canonical bridge between disordered statistical physics and information
theory, and provide hard, *planted* HUSO instances whose ground state is known
in expectation (subject to the channel noise).

### Encoding

A source word $\boldsymbol{\sigma}^\star \in \{-1,+1\}^N$ is encoded by
choosing $M$ random $K$-subsets $I_a \subseteq [N]$ and broadcasting the
parity bits

$$\tau_a = \prod_{i \in I_a} \sigma^\star_i \in \{-1,+1\}, \qquad a = 1,\ldots,M.$$

The code rate is $R = N/M$, so $\alpha = M/N$ controls the redundancy.

### Channel

Each parity bit is transmitted through a binary symmetric channel (BSC) of
cross-over probability $p$, giving observations

$$J_a = \eta_a \, \tau_a, \qquad \eta_a \in \{-1,+1\}, \qquad \mathbb{P}(\eta_a = -1) = p$$

i.i.d. for $a = 1,\ldots,M$.

### Decoding as HUSO

ML decoding is equivalent to minimising the planted $K$-spin Hamiltonian

$$H(\mathbf{s}) = -\sum_{a=1}^{M} J_a \prod_{j \in I_a} s_j, \qquad s_j \in \{-1,+1\}.$$

Up to the global $\mathbb{Z}_2$ symmetry $\mathbf{s} \mapsto -\mathbf{s}$
(present for even $K$), the planted word $\boldsymbol{\sigma}^\star$ is
(whp) the unique ground state below the Shannon capacity
$C(p) = 1 - h_2(p)$, where $h_2$ is the binary entropy. The optimum value
satisfies

$$H_{\min} \leq H(\boldsymbol{\sigma}^\star) = -M + 2\,n_{\mathrm{flip}},$$

with $n_{\mathrm{flip}}$ the number of channel errors. For all instances
shipped here, $n_{\mathrm{flip}}$ is recorded in the file metadata.

### Why this is hard

* **Planted, not random.** Unlike Max-XOR-SAT (where the planted assignment
  is unknown and clauses are i.i.d. uniform), the noiseless limit $p \to 0$
  here is *easy in expectation* (planted state is a perfect codeword) but
  $p > 0$ introduces frustration on a vanishing fraction of clauses.
* **Phase transitions.** As $p$ crosses the dynamical and condensation
  thresholds $p_d(K)$ and $p_c(K)$, the free-energy landscape passes from
  paramagnetic → glassy → ferromagnetic-into-glass, and local-search
  algorithms get stuck in metastable clusters well above the ground state.
* **Channel coding bound.** $R < 1 - h_2(p)$ is necessary for ML decoding to
  succeed; the chosen $(K, R, p)$ grid sits in the regime where decoding is
  information-theoretically possible but algorithmically nontrivial.

## HUSO Encoding

Spin variables $s_i \in \{-1,+1\}$ (`VAR_TYPE = SPIN`). All coefficients are
$\pm 1$ by construction (BSC + ±1 parities), making this a numerically clean
benchmark distinct from Gaussian p-spin.

## Directory Structure

```
10-sourlas-codes/
  instances/                   HUSO instances (.hubo, VAR_TYPE=SPIN)
  models/
    spin/
      instances/               mirror of the spin-model instances
      sourlas.rs               Rust/hues generator (reference copy)
      description.md           mathematical model definition
  scripts/
    generate.sh                self-contained generation wrapper
  results/                     solver outputs
  README.md                    this file
```

## Instance Grid

A $4 \times 4 \times 2 = 32$-point grid is used:

| Axis    | Values                                  |
|---------|-----------------------------------------|
| $N$     | $\{30, 40, 50, 60\}$                    |
| $K$     | $\{3, 4, 5, 6\}$                        |
| $p$     | $\{0.05,\ 0.15\}$                       |
| $M$     | $3N$ (fixed clause density $\alpha=3$)  |

Each instance uses a distinct seed in $\{1,\ldots,32\}$ for full
reproducibility. The rate is $R = 1/3$, well above the BSC capacity at
$p = 0.05$ ($C \approx 0.71$) and below it at $p = 0.15$ ($C \approx 0.39$)
— meaning the $p=0.05$ instances are reliably decodable while the $p=0.15$
instances sit close to or above the Shannon barrier and admit large
optimality gaps.

## Generation

```bash
./scripts/generate.sh [/path/to/hues]
```

or directly:

```bash
cargo run --release --example sourlas -- <N> <M> <K> <p> [output.hubo] [seed]
cargo run --release --example sourlas -- 40 120 3 0.10
cargo run --release --example sourlas -- 50 150 5 0.05 sourlas_n50_m150_k5_p050.hubo 42
```

## Instance Naming

`sourlas_n<N>_m<M>_k<K>_p<PPP>_s<S>.hubo`

where `<PPP>` is the BSC probability $p$ scaled by $1000$ and zero-padded to
four digits (e.g. $p = 0.05 \to$ `p0050`), and `<S>` is the seed.

## Metadata (embedded in each .hubo)

| key           | meaning                                       |
|---------------|-----------------------------------------------|
| `problem`     | `SourlasCode`                                 |
| `n_vars`      | $N$                                           |
| `n_checks`    | $M$                                           |
| `check_width` | $K$                                           |
| `alpha`       | $M/N$                                         |
| `rate`        | $N/M$                                         |
| `p_noise`     | BSC cross-over probability                    |
| `n_flips`     | number of bits flipped by the channel         |
| `planted`     | planted codeword as a string of `+`/`-` signs |
| `seed`        | RNG seed                                      |

Knowing `n_flips` gives the upper bound $H_{\min} \le -M + 2\,n_{\mathrm{flip}}$
on the optimum, useful for tracking solver dual gaps.

## References

- Sourlas, N. (1989). "Spin-glass models as error-correcting codes."
  *Europhys. Lett.* **9**, 315.
- Sourlas, N. (1994). "Spin-glasses, error-correcting codes and finite-temperature
  decoding." *Europhys. Lett.* **25**, 159.
- Nishimori, H. (2001). *Statistical Physics of Spin Glasses and Information
  Processing*, Oxford University Press, Ch. 5.
- Mézard, M. & Montanari, A. (2009). *Information, Physics, and Computation.*
  Oxford University Press, Ch. 6, 11, 15.
