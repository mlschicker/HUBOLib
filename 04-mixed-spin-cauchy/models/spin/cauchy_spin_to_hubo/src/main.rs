//! Mixed-degree Cauchy spin glass — convert RAW (.cspin) → HUSO (.hubo).
//!
//!   H(s) = Σ_T J_T · Π_{i∈T} s_i,   s_i ∈ {-1,+1}, J_T ~ Cauchy(loc, scale)
//!
//! Each coupling in the raw file is written verbatim as the HUBO coefficient
//! (no negation: the Cauchy distribution is symmetric, so sign is absorbed
//! into the sample).

use std::env;
use std::fs;
use std::process;

use hues::model::HuboModel;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: {} <input.cspin> [output.hubo]", args[0]);
        process::exit(1);
    }

    let input = &args[1];
    let output = if args.len() >= 3 {
        args[2].clone()
    } else {
        let stem = input.strip_suffix(".cspin").unwrap_or(input);
        format!("{stem}.hubo")
    };

    let raw = fs::read_to_string(input).unwrap_or_else(|e| {
        eprintln!("Error reading {input}: {e}");
        process::exit(1);
    });

    let mut n: Option<usize> = None;
    let mut m: Option<usize> = None;
    let mut k_min: Option<usize> = None;
    let mut k_max: Option<usize> = None;
    let mut loc: f64 = 0.0;
    let mut scale: f64 = 1.0;
    let mut trunc: f64 = 100.0;
    let mut seed: u64 = 0;
    let mut couplings: Vec<(Vec<usize>, f64)> = Vec::new();
    let mut in_body = false;

    for (lineno, raw_line) in raw.lines().enumerate() {
        let line = raw_line.trim();
        if line.is_empty() { continue; }
        if !in_body {
            let mut tok = line.split_whitespace();
            let key = tok.next().unwrap_or("");
            match key {
                "CAUCHY_SPIN" => {}
                "N" => n = tok.next().and_then(|v| v.parse().ok()),
                "M" => m = tok.next().and_then(|v| v.parse().ok()),
                "K_MIN" => k_min = tok.next().and_then(|v| v.parse().ok()),
                "K_MAX" => k_max = tok.next().and_then(|v| v.parse().ok()),
                "LOC" => loc = tok.next().and_then(|v| v.parse().ok()).unwrap_or(0.0),
                "SCALE" => scale = tok.next().and_then(|v| v.parse().ok()).unwrap_or(1.0),
                "TRUNC" => trunc = tok.next().and_then(|v| v.parse().ok()).unwrap_or(100.0),
                "SEED" => seed = tok.next().and_then(|v| v.parse().ok()).unwrap_or(0),
                "COUPLINGS" => in_body = true,
                _ => eprintln!("warning: unknown header key '{key}' on line {}", lineno + 1),
            }
        } else {
            let toks: Vec<&str> = line.split_whitespace().collect();
            if toks.len() < 2 {
                eprintln!("malformed body line {} in {input}: {line}", lineno + 1);
                process::exit(1);
            }
            let coeff: f64 = toks
                .last()
                .unwrap()
                .parse()
                .unwrap_or_else(|_| {
                    eprintln!("non-float coupling on line {}", lineno + 1);
                    process::exit(1)
                });
            let indices: Vec<usize> = toks[..toks.len() - 1]
                .iter()
                .map(|s| s.parse().unwrap_or_else(|_| {
                    eprintln!("non-integer index on line {}", lineno + 1);
                    process::exit(1)
                }))
                .collect();
            couplings.push((indices, coeff));
        }
    }

    let n = n.unwrap_or_else(|| { eprintln!("missing N in {input}"); process::exit(1) });
    let m = m.unwrap_or(couplings.len());
    let k_min = k_min.unwrap_or(0);
    let k_max = k_max.unwrap_or(0);

    let mut model = HuboModel::spin(n)
        .with_meta("problem", "MixedDegreeCauchySpinGlass")
        .with_meta("n_vars", &n.to_string())
        .with_meta("n_terms_requested", &m.to_string())
        .with_meta("k_min", &k_min.to_string())
        .with_meta("k_max", &k_max.to_string())
        .with_meta("loc", &loc.to_string())
        .with_meta("scale", &scale.to_string())
        .with_meta("trunc", &trunc.to_string())
        .with_meta("seed", &seed.to_string());

    for (indices, coeff) in &couplings {
        model = model.add_term(indices, *coeff);
    }

    let instance = model.build();
    instance.write_to_file(&output).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("HUBO written to {output}");
    eprintln!(
        "  n={n}  m={}  k=[{k_min},{k_max}]  loc={loc}  scale={scale}  trunc={trunc}  seed={seed}",
        instance.n_terms()
    );
}
