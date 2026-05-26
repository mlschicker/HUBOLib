//! Mixed-degree spin glass with Cauchy couplings — RAW instance generator.
//!
//! Samples a random spin-glass instance where each term's arity (degree) is
//! drawn uniformly from `[k_min, k_max]` and each coupling constant is drawn
//! from a standard Cauchy distribution, truncated by rejection to
//! `[-trunc, trunc]` (default `100.0`).
//!
//! Raw format:
//!
//! ```text
//! CAUCHY_SPIN 1
//! N <n>
//! M <m>
//! K_MIN <k_min>
//! K_MAX <k_max>
//! LOC <loc>
//! SCALE <scale>
//! TRUNC <trunc>
//! SEED <seed>
//! COUPLINGS <m_actual>
//! <i1> <i2> ... <ik> <coeff>
//! ...
//! ```

use std::collections::HashSet;
use std::env;
use std::f64::consts::PI;
use std::fmt::Write as _;
use std::fs;
use std::process;

use rand::RngExt;
use rand::SeedableRng;
use rand::rngs::StdRng;
use rand::seq::IndexedRandom;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 5 {
        eprintln!(
            "Usage: {} <n> <m> <k_min> <k_max> [output.cspin] [seed] [loc] [scale] [trunc]",
            args[0]
        );
        process::exit(1);
    }

    let n: usize = args[1].parse().unwrap_or_else(|_| { eprintln!("n invalid"); process::exit(1) });
    let m: usize = args[2].parse().unwrap_or_else(|_| { eprintln!("m invalid"); process::exit(1) });
    let k_min: usize = args[3].parse().unwrap_or_else(|_| { eprintln!("k_min invalid"); process::exit(1) });
    let k_max: usize = args[4].parse().unwrap_or_else(|_| { eprintln!("k_max invalid"); process::exit(1) });
    let output = if args.len() >= 6 {
        args[5].clone()
    } else {
        format!("cauchy_spin_n{n}_m{m}_k{k_min}-{k_max}.cspin")
    };
    let seed: u64 = if args.len() >= 7 { args[6].parse().unwrap_or(42) } else { 42 };
    let loc: f64 = if args.len() >= 8 { args[7].parse().unwrap_or(0.0) } else { 0.0 };
    let scale: f64 = if args.len() >= 9 { args[8].parse().unwrap_or(1.0) } else { 1.0 };
    let trunc: f64 = if args.len() >= 10 { args[9].parse().unwrap_or(100.0) } else { 100.0 };

    if k_min < 1 || k_max < k_min || k_max > n {
        eprintln!("require 1 <= k_min <= k_max <= n (got k_min={k_min}, k_max={k_max}, n={n})");
        process::exit(1);
    }
    if scale <= 0.0 { eprintln!("scale must be > 0"); process::exit(1); }
    if trunc <= 0.0 { eprintln!("trunc must be > 0"); process::exit(1); }

    let max_terms: usize = (k_min..=k_max).map(|k| binomial(n, k)).sum();
    let m_actual = m.min(max_terms);
    if m > max_terms {
        eprintln!("warning: m={m} > Σ_k C({n},k)={max_terms}; capping to {max_terms}");
    }

    let mut rng = StdRng::seed_from_u64(seed);
    let pool: Vec<usize> = (0..n).collect();
    let mut seen: HashSet<Vec<usize>> = HashSet::new();
    let mut couplings: Vec<(Vec<usize>, f64)> = Vec::with_capacity(m_actual);
    let max_attempts = m_actual.saturating_mul(50).max(1000);
    let mut attempts = 0;

    while couplings.len() < m_actual && attempts < max_attempts {
        attempts += 1;
        let k = rng.random_range(k_min..=k_max);
        let mut indices: Vec<usize> = pool.sample(&mut rng, k).copied().collect();
        indices.sort_unstable();
        if !seen.insert(indices.clone()) {
            continue;
        }
        let coeff = sample_cauchy_truncated(&mut rng, loc, scale, trunc);
        couplings.push((indices, coeff));
    }

    if couplings.len() < m_actual {
        eprintln!(
            "warning: only generated {}/{m_actual} unique terms after {attempts} attempts",
            couplings.len()
        );
    }

    let mut out = String::new();
    writeln!(out, "CAUCHY_SPIN 1").unwrap();
    writeln!(out, "N {n}").unwrap();
    writeln!(out, "M {m}").unwrap();
    writeln!(out, "K_MIN {k_min}").unwrap();
    writeln!(out, "K_MAX {k_max}").unwrap();
    writeln!(out, "LOC {loc}").unwrap();
    writeln!(out, "SCALE {scale}").unwrap();
    writeln!(out, "TRUNC {trunc}").unwrap();
    writeln!(out, "SEED {seed}").unwrap();
    writeln!(out, "COUPLINGS {}", couplings.len()).unwrap();
    for (indices, coeff) in &couplings {
        for &i in indices { write!(out, "{i} ").unwrap(); }
        writeln!(out, "{coeff}").unwrap();
    }

    fs::write(&output, out).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("Mixed-degree Cauchy spin raw written to {output}");
    eprintln!(
        "  n={n}  m={}  k=[{k_min},{k_max}]  loc={loc}  scale={scale}  trunc={trunc}  seed={seed}",
        couplings.len()
    );
}

/// Inverse-CDF sampling of Cauchy(loc, scale), with rejection on |x| > trunc.
fn sample_cauchy_truncated(rng: &mut StdRng, loc: f64, scale: f64, trunc: f64) -> f64 {
    loop {
        // Pull u ∈ (0, 1) — clamp away from the open endpoints so tan stays finite.
        let mut u: f64 = rng.random();
        if u <= 0.0 { u = f64::EPSILON; }
        if u >= 1.0 { u = 1.0 - f64::EPSILON; }
        let x = loc + scale * (PI * (u - 0.5)).tan();
        if x.is_finite() && x.abs() <= trunc {
            return x;
        }
    }
}

fn binomial(n: usize, k: usize) -> usize {
    if k > n { return 0; }
    if k == 0 || k == n { return 1; }
    let k = k.min(n - k);
    let mut r = 1usize;
    for i in 0..k { r = r * (n - i) / (i + 1); }
    r
}
