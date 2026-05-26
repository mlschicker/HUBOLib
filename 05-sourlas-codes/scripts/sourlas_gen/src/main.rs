//! Sourlas code — RAW instance generator.
//!
//! Samples a planted codeword σ* ∈ {-1,+1}^n, m random K-subsets I_a, and
//! BSC noise η_a ∈ {-1,+1} with P(η = -1) = p_noise. Writes the observed
//! ±1 couplings J_a = η_a · ∏_{i∈I_a} σ*_i to a plain-text `.sourlas` file.
//!
//! Raw format:
//!
//! ```text
//! SOURLAS 1
//! N <n>
//! M <m>
//! K <k>
//! P_NOISE <p>
//! SEED <seed>
//! N_FLIPS <n_flips>
//! PLANTED <±-string of length n>
//! CHECKS <m>
//! <i1> <i2> ... <ik> <J_observed>      # J ∈ {+1, -1}
//! ...
//! ```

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
    if args.len() < 5 {
        eprintln!("Usage: {} <n> <m> <k> <p_noise> [output.sourlas] [seed]", args[0]);
        process::exit(1);
    }

    let n: usize = args[1].parse().unwrap_or_else(|_| { eprintln!("n invalid"); process::exit(1) });
    let m: usize = args[2].parse().unwrap_or_else(|_| { eprintln!("m invalid"); process::exit(1) });
    let k: usize = args[3].parse().unwrap_or_else(|_| { eprintln!("k invalid"); process::exit(1) });
    let p_noise: f64 = args[4].parse().unwrap_or_else(|_| { eprintln!("p_noise invalid"); process::exit(1) });

    if k < 2 || k > n { eprintln!("require 2 <= k <= n"); process::exit(1); }
    if !(0.0..=0.5).contains(&p_noise) { eprintln!("p_noise must lie in [0, 0.5]"); process::exit(1); }

    let output = if args.len() >= 6 {
        args[5].clone()
    } else {
        let p_tag = (p_noise * 1000.0).round() as u32;
        format!("sourlas_n{n}_m{m}_k{k}_p{p_tag:04}.sourlas")
    };
    let seed: u64 = if args.len() >= 7 { args[6].parse().unwrap_or(42) } else { 42 };

    let mut rng = StdRng::seed_from_u64(seed);

    let planted: Vec<i8> = (0..n)
        .map(|_| if rng.random_bool(0.5) { 1i8 } else { -1i8 })
        .collect();

    let pool: Vec<usize> = (0..n).collect();
    let mut checks: Vec<(Vec<usize>, i8)> = Vec::with_capacity(m);
    let mut n_flips: usize = 0;

    for _ in 0..m {
        let mut indices: Vec<usize> = pool.sample(&mut rng, k).copied().collect();
        indices.sort_unstable();
        let mut tau: i32 = 1;
        for &i in &indices { tau *= planted[i] as i32; }
        let eta: i32 = if rng.random_bool(p_noise) { n_flips += 1; -1 } else { 1 };
        let j_obs = (eta * tau) as i8;
        checks.push((indices, j_obs));
    }

    let planted_str: String = planted.iter().map(|&s| if s == 1 { '+' } else { '-' }).collect();

    let mut out = String::new();
    writeln!(out, "SOURLAS 1").unwrap();
    writeln!(out, "N {n}").unwrap();
    writeln!(out, "M {m}").unwrap();
    writeln!(out, "K {k}").unwrap();
    writeln!(out, "P_NOISE {p_noise}").unwrap();
    writeln!(out, "SEED {seed}").unwrap();
    writeln!(out, "N_FLIPS {n_flips}").unwrap();
    writeln!(out, "PLANTED {planted_str}").unwrap();
    writeln!(out, "CHECKS {}", checks.len()).unwrap();
    for (indices, j) in &checks {
        for &i in indices { write!(out, "{i} ").unwrap(); }
        writeln!(out, "{}", if *j >= 0 { "+1" } else { "-1" }).unwrap();
    }

    fs::write(&output, out).unwrap_or_else(|e| { eprintln!("Error writing {output}: {e}"); process::exit(1) });
    eprintln!("Sourlas-{k} raw written to {output}");
    eprintln!("  n={n}  m={m}  k={k}  p={p_noise}  flips={n_flips}  seed={seed}");
}
