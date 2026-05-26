//! Max-XOR-k-SAT — convert RAW (.xorsat) → HUSO (.hubo).
//!
//!   H(s) = −Σ_c b_c · Π_{j∈c} s_j        b_c ∈ {-1,+1}
//!
//! Equivalent monomials are aggregated (a duplicate clause adds the parities).

use std::collections::HashMap;
use std::env;
use std::fs;
use std::process;

use hues::model::HuboModel;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: {} <input.xorsat> [output.hubo]", args[0]);
        process::exit(1);
    }

    let input = &args[1];
    let output = if args.len() >= 3 {
        args[2].clone()
    } else {
        let stem = input.strip_suffix(".xorsat").unwrap_or(input);
        format!("{stem}.hubo")
    };

    let raw = fs::read_to_string(input).unwrap_or_else(|e| {
        eprintln!("Error reading {input}: {e}");
        process::exit(1);
    });

    let mut n: Option<usize> = None;
    let mut m: Option<usize> = None;
    let mut k: Option<usize> = None;
    let mut seed: u64 = 0;
    let mut clauses: Vec<(Vec<usize>, i8)> = Vec::new();
    let mut in_body = false;

    for (lineno, raw_line) in raw.lines().enumerate() {
        let line = raw_line.trim();
        if line.is_empty() { continue; }
        if !in_body {
            let mut tok = line.split_whitespace();
            let key = tok.next().unwrap_or("");
            match key {
                "MAX_XOR_SAT" => {}
                "N" => n = tok.next().and_then(|v| v.parse().ok()),
                "M" => m = tok.next().and_then(|v| v.parse().ok()),
                "K" => k = tok.next().and_then(|v| v.parse().ok()),
                "SEED" => seed = tok.next().and_then(|v| v.parse().ok()).unwrap_or(0),
                "CLAUSES" => in_body = true,
                _ => eprintln!("warning: unknown header key '{key}' on line {}", lineno + 1),
            }
        } else {
            let toks: Vec<&str> = line.split_whitespace().collect();
            if toks.len() < 2 {
                eprintln!("malformed body line {} in {input}: {line}", lineno + 1);
                process::exit(1);
            }
            let parity: i8 = match *toks.last().unwrap() {
                "+1" | "1" => 1,
                "-1" => -1,
                other => { eprintln!("expected ±1 parity, got '{other}' on line {}", lineno + 1); process::exit(1); }
            };
            let indices: Vec<usize> = toks[..toks.len() - 1]
                .iter()
                .map(|s| s.parse().unwrap_or_else(|_| {
                    eprintln!("non-integer index on line {}", lineno + 1);
                    process::exit(1)
                }))
                .collect();
            clauses.push((indices, parity));
        }
    }

    let n = n.unwrap_or_else(|| { eprintln!("missing N in {input}"); process::exit(1) });
    let m = m.unwrap_or(clauses.len());
    let k = k.unwrap_or(0);
    let alpha = m as f64 / n as f64;

    let mut term_map: HashMap<Vec<usize>, f64> = HashMap::new();
    for (indices, parity) in &clauses {
        *term_map.entry(indices.clone()).or_insert(0.0) += -(*parity as f64);
    }

    let mut model = HuboModel::spin(n)
        .with_meta("problem", "MaxXORSAT")
        .with_meta("n_vars", &n.to_string())
        .with_meta("n_clauses", &m.to_string())
        .with_meta("clause_width", &k.to_string())
        .with_meta("alpha", &format!("{alpha:.3}"))
        .with_meta("seed", &seed.to_string());

    for (indices, coeff) in &term_map {
        if coeff.abs() > 1e-12 {
            model = model.add_term(indices, *coeff);
        }
    }

    let instance = model.build();
    instance.write_to_file(&output).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("HUBO written to {output}");
    eprintln!("  n={n}  m={m}  k={k}  alpha={alpha:.2}  distinct_terms={}  seed={seed}", instance.n_terms());
}
