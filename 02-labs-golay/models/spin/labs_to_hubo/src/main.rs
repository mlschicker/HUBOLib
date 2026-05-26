//! LABS — convert RAW (.labs) → HUSO (.hubo).
//!
//!   E(s) = Σ_{k=1}^{L-1} ( Σ_{i=0}^{L-1-k} s_i · s_{i+k} )²

use std::env;
use std::fs;
use std::process;

use hues::model::HuboModel;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: {} <input.labs> [output.hubo]", args[0]);
        process::exit(1);
    }

    let input = &args[1];
    let output = if args.len() >= 3 {
        args[2].clone()
    } else {
        let stem = input.strip_suffix(".labs").unwrap_or(input);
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
            "LABS" => {}
            "L" => l = tok.next().and_then(|v| v.parse().ok()),
            other => eprintln!("warning: unknown key '{other}' in {input}"),
        }
    }
    let l = l.unwrap_or_else(|| { eprintln!("missing L in {input}"); process::exit(1) });

    let model = HuboModel::spin(l)
        .with_meta("problem", "LABS")
        .with_meta("N", &l.to_string());

    let mut objective = model.expr_const(0.0);
    for k in 1..l {
        let mut autocorr = model.expr_const(0.0);
        for i in 0..(l - k) {
            autocorr = autocorr + model.expr_var(i) * model.expr_var(i + k);
        }
        objective = objective + autocorr.pow(2);
    }

    let instance = model.add_expr(objective).build();
    instance.write_to_file(&output).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("LABS HUBO written to {output}  (L={l}, terms={}, offset={})",
              instance.n_terms(), instance.offset);
}
