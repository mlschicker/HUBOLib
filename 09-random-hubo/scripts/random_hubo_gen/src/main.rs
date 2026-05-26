//! Random degree-k HUBO — RAW instance generator.
//!
//! Samples m random k-subsets of [n] (rejection sampling, no duplicates)
//! and assigns each a uniform coefficient in [-coeff_max, coeff_max].
//!
//! Raw format:
//!
//! ```text
//! RANDOM_HUBO 1
//! N <n>
//! M <m>
//! K <k>
//! COEFF_MAX <coeff_max>
//! SEED <seed>
//! TERMS <m_actual>
//! <i1> <i2> ... <ik> <J>
//! ...
//! ```

use std::collections::HashSet;
use std::env;
use std::fmt::Write as _;
use std::fs;
use std::process;

use rand::RngExt;
use rand::SeedableRng;
use rand::rngs::StdRng;
use rand::seq::IndexedRandom;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 4 {
        eprintln!("Usage: {} <n> <m> <k> [output.rhubo] [seed] [coeff_max]", args[0]);
        process::exit(1);
    }

    let n: usize = args[1].parse().unwrap_or_else(|_| { eprintln!("n invalid"); process::exit(1) });
    let m: usize = args[2].parse().unwrap_or_else(|_| { eprintln!("m invalid"); process::exit(1) });
    let k: usize = args[3].parse().unwrap_or_else(|_| { eprintln!("k invalid"); process::exit(1) });
    if k < 1 || k > n { eprintln!("require 1 <= k <= n"); process::exit(1); }

    let output = if args.len() >= 5 { args[4].clone() } else { format!("random_hubo_n{n}_m{m}_k{k}.rhubo") };
    let seed: u64 = if args.len() >= 6 { args[5].parse().unwrap_or(42) } else { 42 };
    let coeff_max: f64 = if args.len() >= 7 { args[6].parse().unwrap_or(10.0) } else { 10.0 };

    let max_terms = binomial(n, k);
    let m_actual = m.min(max_terms);
    if m > max_terms {
        eprintln!("warning: m={m} > C({n},{k})={max_terms}; capping to {max_terms}");
    }

    let mut rng = StdRng::seed_from_u64(seed);
    let pool: Vec<usize> = (0..n).collect();
    let mut seen: HashSet<Vec<usize>> = HashSet::new();
    let mut terms: Vec<(Vec<usize>, f64)> = Vec::with_capacity(m_actual);
    let max_attempts = m_actual * 20;
    let mut attempts = 0;

    while terms.len() < m_actual && attempts < max_attempts {
        let mut indices: Vec<usize> = pool.sample(&mut rng, k).copied().collect();
        indices.sort_unstable();
        if seen.insert(indices.clone()) {
            let coeff = (rng.random::<f64>() * 2.0 - 1.0) * coeff_max;
            terms.push((indices, coeff));
        }
        attempts += 1;
    }

    let mut out = String::new();
    writeln!(out, "RANDOM_HUBO 1").unwrap();
    writeln!(out, "N {n}").unwrap();
    writeln!(out, "M {m}").unwrap();
    writeln!(out, "K {k}").unwrap();
    writeln!(out, "COEFF_MAX {coeff_max}").unwrap();
    writeln!(out, "SEED {seed}").unwrap();
    writeln!(out, "TERMS {}", terms.len()).unwrap();
    for (indices, coeff) in &terms {
        for &i in indices { write!(out, "{i} ").unwrap(); }
        writeln!(out, "{coeff}").unwrap();
    }

    fs::write(&output, out).unwrap_or_else(|e| { eprintln!("Error writing {output}: {e}"); process::exit(1) });
    eprintln!("Random HUBO raw written to {output}");
    eprintln!("  n={n}  m={}  k={k}  coeff_max={coeff_max}  seed={seed}", terms.len());
}

fn binomial(n: usize, k: usize) -> usize {
    if k > n { return 0; }
    if k == 0 || k == n { return 1; }
    let k = k.min(n - k);
    let mut r = 1usize;
    for i in 0..k { r = r * (n - i) / (i + 1); }
    r
}
