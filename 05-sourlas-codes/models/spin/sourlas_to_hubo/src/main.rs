//! Sourlas code — convert RAW (.sourlas) → HUSO (.hubo).
//!
//!   H(s) = −Σ_a J_a · Π_{i ∈ I_a} s_i,   J_a ∈ {+1, -1}
//!
//! Duplicate index tuples (rare with i.i.d. K-subset sampling) are aggregated.
//! Planted-codeword metadata is preserved in the HUBO META block so callers
//! can recompute H(σ*) = −M + 2·n_flips.

use std::collections::HashMap;
use std::env;
use std::fs;
use std::process;

use hues::model::HuboModel;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: {} <input.sourlas> [output.hubo]", args[0]);
        process::exit(1);
    }

    let input = &args[1];
    let output = if args.len() >= 3 {
        args[2].clone()
    } else {
        let stem = input.strip_suffix(".sourlas").unwrap_or(input);
        format!("{stem}.hubo")
    };

    let raw = fs::read_to_string(input).unwrap_or_else(|e| {
        eprintln!("Error reading {input}: {e}");
        process::exit(1);
    });

    let mut n: Option<usize> = None;
    let mut m: Option<usize> = None;
    let mut k: Option<usize> = None;
    let mut p_noise: f64 = 0.0;
    let mut seed: u64 = 0;
    let mut n_flips: usize = 0;
    let mut planted = String::new();
    let mut checks: Vec<(Vec<usize>, i8)> = Vec::new();
    let mut in_body = false;

    for (lineno, raw_line) in raw.lines().enumerate() {
        let line = raw_line.trim();
        if line.is_empty() { continue; }
        if !in_body {
            let mut tok = line.split_whitespace();
            let key = tok.next().unwrap_or("");
            match key {
                "SOURLAS" => {}
                "N" => n = tok.next().and_then(|v| v.parse().ok()),
                "M" => m = tok.next().and_then(|v| v.parse().ok()),
                "K" => k = tok.next().and_then(|v| v.parse().ok()),
                "P_NOISE" => p_noise = tok.next().and_then(|v| v.parse().ok()).unwrap_or(0.0),
                "SEED" => seed = tok.next().and_then(|v| v.parse().ok()).unwrap_or(0),
                "N_FLIPS" => n_flips = tok.next().and_then(|v| v.parse().ok()).unwrap_or(0),
                "PLANTED" => planted = tok.next().unwrap_or("").to_string(),
                "CHECKS" => in_body = true,
                _ => eprintln!("warning: unknown header key '{key}' on line {}", lineno + 1),
            }
        } else {
            let toks: Vec<&str> = line.split_whitespace().collect();
            if toks.len() < 2 {
                eprintln!("malformed body line {} in {input}: {line}", lineno + 1);
                process::exit(1);
            }
            let j: i8 = match *toks.last().unwrap() {
                "+1" | "1" => 1,
                "-1" => -1,
                other => { eprintln!("expected ±1 coupling, got '{other}' on line {}", lineno + 1); process::exit(1); }
            };
            let indices: Vec<usize> = toks[..toks.len() - 1]
                .iter()
                .map(|s| s.parse().unwrap_or_else(|_| {
                    eprintln!("non-integer index on line {}", lineno + 1);
                    process::exit(1)
                }))
                .collect();
            checks.push((indices, j));
        }
    }

    let n = n.unwrap_or_else(|| { eprintln!("missing N in {input}"); process::exit(1) });
    let m = m.unwrap_or(checks.len());
    let k = k.unwrap_or(0);
    let alpha = m as f64 / n as f64;
    let rate = 1.0 / alpha;

    let mut term_map: HashMap<Vec<usize>, f64> = HashMap::new();
    for (indices, j) in &checks {
        *term_map.entry(indices.clone()).or_insert(0.0) += -(*j as f64);
    }

    let mut model = HuboModel::spin(n);
    for (indices, coeff) in &term_map {
        if coeff.abs() > 1e-12 {
            model = model.add_term(indices, *coeff);
        }
    }
    let instance = model.build();

    let meta: Vec<(String, String)> = vec![
        ("problem".into(), "SourlasCode".into()),
        ("n_vars".into(), n.to_string()),
        ("n_checks".into(), m.to_string()),
        ("check_width".into(), k.to_string()),
        ("alpha".into(), format!("{alpha:.3}")),
        ("rate".into(), format!("{rate:.4}")),
        ("p_noise".into(), format!("{p_noise:.4}")),
        ("n_flips".into(), n_flips.to_string()),
        ("planted".into(), planted),
        ("seed".into(), seed.to_string()),
    ];
    fs::write(&output, instance.to_hubo_tl(Some(meta))).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("Sourlas-{k} HUBO written to {output}");
    eprintln!(
        "  n={n}  m={m}  k={k}  alpha={alpha:.2}  rate={rate:.3}  p={p_noise}  flips={n_flips}  distinct_terms={}  seed={seed}",
        instance.n_terms()
    );
}
