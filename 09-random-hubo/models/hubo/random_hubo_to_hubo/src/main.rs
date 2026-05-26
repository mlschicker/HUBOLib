//! Random degree-k HUBO — convert RAW (.rhubo) → binary HUBO (.hubo).
//!
//!   f(x) = Σ_T J_T · Π_{i∈T} x_i,    x_i ∈ {0,1}

use std::env;
use std::fs;
use std::process;

use hues::model::HuboModel;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: {} <input.rhubo> [output.hubo]", args[0]);
        process::exit(1);
    }

    let input = &args[1];
    let output = if args.len() >= 3 {
        args[2].clone()
    } else {
        let stem = input.strip_suffix(".rhubo").unwrap_or(input);
        format!("{stem}.hubo")
    };

    let raw = fs::read_to_string(input).unwrap_or_else(|e| {
        eprintln!("Error reading {input}: {e}");
        process::exit(1);
    });

    let mut n: Option<usize> = None;
    let mut m: Option<usize> = None;
    let mut k: Option<usize> = None;
    let mut coeff_max: f64 = 10.0;
    let mut seed: u64 = 0;
    let mut terms: Vec<(Vec<usize>, f64)> = Vec::new();
    let mut in_body = false;

    for (lineno, raw_line) in raw.lines().enumerate() {
        let line = raw_line.trim();
        if line.is_empty() { continue; }
        if !in_body {
            let mut tok = line.split_whitespace();
            let key = tok.next().unwrap_or("");
            match key {
                "RANDOM_HUBO" => {}
                "N" => n = tok.next().and_then(|v| v.parse().ok()),
                "M" => m = tok.next().and_then(|v| v.parse().ok()),
                "K" => k = tok.next().and_then(|v| v.parse().ok()),
                "COEFF_MAX" => coeff_max = tok.next().and_then(|v| v.parse().ok()).unwrap_or(10.0),
                "SEED" => seed = tok.next().and_then(|v| v.parse().ok()).unwrap_or(0),
                "TERMS" => in_body = true,
                _ => eprintln!("warning: unknown header key '{key}' on line {}", lineno + 1),
            }
        } else {
            let toks: Vec<&str> = line.split_whitespace().collect();
            if toks.len() < 2 {
                eprintln!("malformed body line {} in {input}: {line}", lineno + 1);
                process::exit(1);
            }
            let coeff: f64 = toks[toks.len() - 1].parse().unwrap_or_else(|_| {
                eprintln!("non-numeric coefficient on line {}", lineno + 1);
                process::exit(1)
            });
            let indices: Vec<usize> = toks[..toks.len() - 1]
                .iter()
                .map(|s| s.parse().unwrap_or_else(|_| {
                    eprintln!("non-integer index on line {}", lineno + 1);
                    process::exit(1)
                }))
                .collect();
            terms.push((indices, coeff));
        }
    }

    let n = n.unwrap_or_else(|| { eprintln!("missing N in {input}"); process::exit(1) });
    let m = m.unwrap_or(terms.len());
    let k = k.unwrap_or(0);

    let mut model = HuboModel::binary(n)
        .with_meta("problem", "RandomHUBO")
        .with_meta("n_vars", &n.to_string())
        .with_meta("n_terms_requested", &m.to_string())
        .with_meta("degree", &k.to_string())
        .with_meta("coeff_max", &coeff_max.to_string())
        .with_meta("seed", &seed.to_string());

    for (indices, coeff) in &terms {
        model = model.add_term(indices, *coeff);
    }

    let instance = model.build();
    instance.write_to_file(&output).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("HUBO written to {output}");
    eprintln!("  n={n}  m={}  k={k}  coeff_max={coeff_max}  seed={seed}", instance.n_terms());
}
