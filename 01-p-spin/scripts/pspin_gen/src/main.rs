//! p-spin — RAW instance generator.
//!
//! Samples a random p-spin instance with i.i.d. Gaussian couplings
//! J ∼ N(0,1) and writes it to a plain-text `.pspin` file.
//!
//! Raw format:
//!
//! ```text
//! PSPIN 1
//! N <n>
//! P <p>
//! M <m>
//! SEED <seed>
//! COUPLING_DIST N(0,1)
//! TERMS <m_actual>
//! <i1> <i2> ... <ip> <J>
//! ...
//! ```

use std::collections::HashSet;
use std::env;
use std::fmt::Write as _;
use std::fs;
use std::process;

use rand::SeedableRng;
use rand::rngs::StdRng;
use rand::seq::IndexedRandom;
use rand_distr::{Distribution, StandardNormal};

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 {
        eprintln!("Usage: {} <n_vars> <p_order> [n_terms] [output.pspin] [seed]", args[0]);
        process::exit(1);
    }

    let n: usize = args[1].parse().unwrap_or_else(|_| { eprintln!("n_vars invalid"); process::exit(1) });
    let p: usize = args[2].parse().unwrap_or_else(|_| { eprintln!("p_order invalid"); process::exit(1) });
    if p > n || p < 1 { eprintln!("require 1 <= p <= n"); process::exit(1); }

    let max_terms = binomial(n, p);
    let default_m = (max_terms / 2).min(500);
    let n_terms: usize = if args.len() >= 4 {
        args[3].parse().unwrap_or(default_m)
    } else { default_m };
    let n_terms = n_terms.min(max_terms);

    let output = if args.len() >= 5 {
        args[4].clone()
    } else {
        format!("pspin_n{n}_p{p}_m{n_terms}.pspin")
    };
    let seed: u64 = if args.len() >= 6 { args[5].parse().unwrap_or(42) } else { 42 };

    let mut rng = StdRng::seed_from_u64(seed);
    let pool: Vec<usize> = (0..n).collect();
    let mut seen: HashSet<Vec<usize>> = HashSet::new();
    let mut terms: Vec<(Vec<usize>, f64)> = Vec::with_capacity(n_terms);

    while terms.len() < n_terms {
        let mut indices: Vec<usize> = pool.sample(&mut rng, p).copied().collect();
        indices.sort_unstable();
        if seen.insert(indices.clone()) {
            let coeff: f64 = StandardNormal.sample(&mut rng);
            terms.push((indices, coeff));
        }
    }

    let mut out = String::new();
    writeln!(out, "PSPIN 1").unwrap();
    writeln!(out, "N {n}").unwrap();
    writeln!(out, "P {p}").unwrap();
    writeln!(out, "M {n_terms}").unwrap();
    writeln!(out, "SEED {seed}").unwrap();
    writeln!(out, "COUPLING_DIST N(0,1)").unwrap();
    writeln!(out, "TERMS {}", terms.len()).unwrap();
    for (indices, coeff) in &terms {
        for &i in indices { write!(out, "{i} ").unwrap(); }
        writeln!(out, "{coeff}").unwrap();
    }

    fs::write(&output, out).unwrap_or_else(|e| { eprintln!("Error writing {output}: {e}"); process::exit(1) });
    eprintln!("p-spin raw written to {output}");
    eprintln!("  n={n}  p={p}  m={}  seed={seed}", terms.len());
}

fn binomial(n: usize, k: usize) -> usize {
    if k > n { return 0; }
    if k == 0 || k == n { return 1; }
    let k = k.min(n - k);
    let mut r = 1usize;
    for i in 0..k { r = r * (n - i) / (i + 1); }
    r
}
