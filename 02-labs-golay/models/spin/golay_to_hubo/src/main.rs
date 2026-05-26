//! Golay-pair — convert RAW (.golay) → HUSO (.hubo).
//!
//!   E = Σ_{k=1}^{L-1} ( corr_a(k) + corr_b(k) )²
//!
//! Variable layout: a_i → index i, b_i → index L+i.

use std::env;
use std::fs;
use std::process;

use hues::model::HuboModel;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: {} <input.golay> [output.hubo]", args[0]);
        process::exit(1);
    }

    let input = &args[1];
    let output = if args.len() >= 3 {
        args[2].clone()
    } else {
        let stem = input.strip_suffix(".golay").unwrap_or(input);
        format!("{stem}.hubo")
    };

    let raw = fs::read_to_string(input).unwrap_or_else(|e| {
        eprintln!("Error reading {input}: {e}");
        process::exit(1);
    });

    let mut l: Option<usize> = None;
    for line in raw.lines() {
        let line = line.trim();
        if line.is_empty() { continue; }
        let mut tok = line.split_whitespace();
        match tok.next().unwrap_or("") {
            "GOLAY" => {}
            "L" => l = tok.next().and_then(|v| v.parse().ok()),
            other => eprintln!("warning: unknown key '{other}' in {input}"),
        }
    }
    let l = l.unwrap_or_else(|| { eprintln!("missing L in {input}"); process::exit(1) });
    if l < 2 {
        eprintln!("L must be at least 2");
        process::exit(1);
    }

    let a = |i: usize| i;
    let b = |i: usize| l + i;

    let model = HuboModel::spin(2 * l)
        .with_meta("problem", "BinaryGolayPairs")
        .with_meta("n", &l.to_string());

    let mut obj = model.expr_const(0.0);
    for k in 1..l {
        let mut corr_a = model.expr_const(0.0);
        let mut corr_b = model.expr_const(0.0);
        for j in 0..(l - k) {
            corr_a = corr_a + model.expr_var(a(j)) * model.expr_var(a(j + k));
            corr_b = corr_b + model.expr_var(b(j)) * model.expr_var(b(j + k));
        }
        let sum = corr_a + corr_b;
        obj = obj + sum.pow(2);
    }

    let instance = model.add_expr(obj).build();
    fs::write(&output, instance.to_huso_tl(None)).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("Golay HUBO written to {output}  (L={l}, vars={}, terms={})",
              2 * l, instance.n_terms());
}
