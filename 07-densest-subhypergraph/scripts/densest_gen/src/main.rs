//! Densest-subhypergraph — RAW instance generator (random k-uniform hypergraph).
//!
//! Samples m distinct random k-subsets of [n] and writes them in the .hgr
//! format used by densest_to_hubo:
//!
//! ```text
//! p dsg <n_vertices> <n_edges> <edge_order>
//! v1 v2 ... vk    (1-based vertex ids, one hyperedge per line)
//! ```
//!
//! The target subset size t is *not* part of the raw instance — it's a
//! property of the HUBO encoding and is supplied separately to the converter.

use std::collections::HashSet;
use std::env;
use std::fmt::Write as _;
use std::fs;
use std::process;

use rand::SeedableRng;
use rand::rngs::StdRng;
use rand::seq::IndexedRandom;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 4 {
        eprintln!("Usage: {} <n> <m> <k> [output.hgr] [seed]", args[0]);
        process::exit(1);
    }

    let n: usize = args[1].parse().unwrap_or_else(|_| { eprintln!("n invalid"); process::exit(1) });
    let m: usize = args[2].parse().unwrap_or_else(|_| { eprintln!("m invalid"); process::exit(1) });
    let k: usize = args[3].parse().unwrap_or_else(|_| { eprintln!("k invalid"); process::exit(1) });
    if k < 2 || k > n { eprintln!("require 2 <= k <= n"); process::exit(1); }

    let output = if args.len() >= 5 { args[4].clone() } else { format!("densest_n{n}_m{m}_k{k}.hgr") };
    let seed: u64 = if args.len() >= 6 { args[5].parse().unwrap_or(42) } else { 42 };

    let mut rng = StdRng::seed_from_u64(seed);
    let pool: Vec<usize> = (0..n).collect();
    let mut seen: HashSet<Vec<usize>> = HashSet::new();
    let max_attempts = m * 20;
    let mut attempts = 0;

    while seen.len() < m && attempts < max_attempts {
        let mut indices: Vec<usize> = pool.sample(&mut rng, k).copied().collect();
        indices.sort_unstable();
        seen.insert(indices);
        attempts += 1;
    }

    let mut edges: Vec<Vec<usize>> = seen.into_iter().collect();
    edges.sort();
    let actual_m = edges.len();

    let mut out = String::new();
    writeln!(out, "p dsg {n} {actual_m} {k}").unwrap();
    for e in &edges {
        let line: Vec<String> = e.iter().map(|v| (v + 1).to_string()).collect();
        writeln!(out, "{}", line.join(" ")).unwrap();
    }

    fs::write(&output, out).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("Hypergraph written to {output}  (n={n}  m={actual_m}  k={k}  seed={seed})");
}
