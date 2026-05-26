//! Max-XOR-k-SAT — RAW instance generator.
//!
//! Samples m random k-ary XOR clauses with uniform ±1 parity and writes a
//! plain-text `.xorsat` file:
//!
//! ```text
//! MAX_XOR_SAT 1
//! N <n>
//! M <m>
//! K <k>
//! SEED <seed>
//! CLAUSES <m>
//! <i1> <i2> ... <ik> <parity>     # parity ∈ {+1, -1}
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
    if args.len() < 4 {
        eprintln!("Usage: {} <n> <m> <k> [output.xorsat] [seed]", args[0]);
        process::exit(1);
    }

    let n: usize = args[1].parse().unwrap_or_else(|_| { eprintln!("n invalid"); process::exit(1) });
    let m: usize = args[2].parse().unwrap_or_else(|_| { eprintln!("m invalid"); process::exit(1) });
    let k: usize = args[3].parse().unwrap_or_else(|_| { eprintln!("k invalid"); process::exit(1) });
    if k < 2 || k > n { eprintln!("require 2 <= k <= n"); process::exit(1); }

    let output = if args.len() >= 5 { args[4].clone() } else { format!("max_xor_n{n}_m{m}_k{k}.xorsat") };
    let seed: u64 = if args.len() >= 6 { args[5].parse().unwrap_or(42) } else { 42 };

    let mut rng = StdRng::seed_from_u64(seed);
    let pool: Vec<usize> = (0..n).collect();
    let mut clauses: Vec<(Vec<usize>, i8)> = Vec::with_capacity(m);

    for _ in 0..m {
        let mut indices: Vec<usize> = pool.sample(&mut rng, k).copied().collect();
        indices.sort_unstable();
        let parity: i8 = if rng.random_bool(0.5) { 1 } else { -1 };
        clauses.push((indices, parity));
    }

    let mut out = String::new();
    writeln!(out, "MAX_XOR_SAT 1").unwrap();
    writeln!(out, "N {n}").unwrap();
    writeln!(out, "M {m}").unwrap();
    writeln!(out, "K {k}").unwrap();
    writeln!(out, "SEED {seed}").unwrap();
    writeln!(out, "CLAUSES {}", clauses.len()).unwrap();
    for (indices, parity) in &clauses {
        for &i in indices { write!(out, "{i} ").unwrap(); }
        writeln!(out, "{}", if *parity >= 0 { "+1" } else { "-1" }).unwrap();
    }

    fs::write(&output, out).unwrap_or_else(|e| { eprintln!("Error writing {output}: {e}"); process::exit(1) });
    eprintln!("Max-XOR-{k}-SAT raw written to {output}");
    eprintln!("  n={n}  m={m}  k={k}  seed={seed}");
}
