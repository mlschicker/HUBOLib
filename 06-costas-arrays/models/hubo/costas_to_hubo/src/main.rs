//! Costas array — convert RAW (.costas) → binary HUBO (.hubo).
//!
//! Penalty Hamiltonian with row/column permutation constraints and the
//! distinct-displacement c² − c penalty. See costas.rs for the original
//! derivation.

use std::env;
use std::fs;
use std::process;

use hues::model::HuboModel;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: {} <input.costas> [output.hubo]", args[0]);
        process::exit(1);
    }

    let input = &args[1];
    let output = if args.len() >= 3 {
        args[2].clone()
    } else {
        let stem = input.strip_suffix(".costas").unwrap_or(input);
        format!("{stem}.hubo")
    };

    let raw = fs::read_to_string(input).unwrap_or_else(|e| {
        eprintln!("Error reading {input}: {e}");
        process::exit(1);
    });

    let mut n: Option<usize> = None;
    for line in raw.lines() {
        let line = line.trim();
        if line.is_empty() { continue; }
        let mut tok = line.split_whitespace();
        match tok.next().unwrap_or("") {
            "COSTAS" => {}
            "N" => n = tok.next().and_then(|v| v.parse().ok()),
            other => eprintln!("warning: unknown key '{other}' in {input}"),
        }
    }
    let n = n.unwrap_or_else(|| { eprintln!("missing N in {input}"); process::exit(1) });
    if n < 2 {
        eprintln!("n must be at least 2");
        process::exit(1);
    }

    let idx = |i: usize, j: usize| i * n + j;
    let p_cos: f64 = 1.0;
    let p_rc: f64 = p_cos * (n as f64 + 1.0) * (n as f64);

    let model = HuboModel::binary(n * n)
        .with_meta("problem", "CostasArray")
        .with_meta("n", &n.to_string());

    let mut obj = model.expr_const(0.0);

    // Row constraints
    for i in 0..n {
        let mut row_sum = model.expr_const(0.0);
        for j in 0..n {
            row_sum = row_sum + model.expr_var(idx(i, j));
        }
        let penalty = row_sum - model.expr_const(1.0);
        obj = obj + penalty.pow(2) * model.expr_const(p_rc);
    }

    // Column constraints
    for j in 0..n {
        let mut col_sum = model.expr_const(0.0);
        for i in 0..n {
            col_sum = col_sum + model.expr_var(idx(i, j));
        }
        let penalty = col_sum - model.expr_const(1.0);
        obj = obj + penalty.pow(2) * model.expr_const(p_rc);
    }

    // Costas distinct-displacement constraint
    for k in 1..n {
        let d_min = -(n as isize - 1);
        let d_max = n as isize - 1;
        for d in d_min..=d_max {
            if d == 0 { continue; }
            let mut c_kd = model.expr_const(0.0);
            for i in 0..(n - k) {
                for j in 0..n {
                    let jd = j as isize + d;
                    if jd < 0 || jd >= n as isize { continue; }
                    c_kd = c_kd + model.expr_var(idx(i, j)) * model.expr_var(idx(i + k, jd as usize));
                }
            }
            let c_sq = c_kd.clone().pow(2);
            obj = obj + (c_sq - c_kd) * model.expr_const(p_cos);
        }
    }

    let instance = model.add_expr(obj).build();
    instance.write_to_file(&output).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("Costas HUBO written to {output}  (n={n}, vars={}, terms={})",
              n * n, instance.n_terms());
}
