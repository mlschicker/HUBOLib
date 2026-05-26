//! Densest subhypergraph — convert RAW (.hgr) + size t → binary HUBO.
//!
//!   H(x) = −Σ_{e∈E} Π_{v∈e} x_v  +  P·(Σ_v x_v − t)²
//!
//! Penalty P = |E| + 1. Expanding the size constraint:
//!   linear:    (1 − 2t)·x_v  per vertex
//!   quadratic: 2·x_u·x_v      per pair
//!
//! The target size t is supplied either via `--t <t>` or, if the input file
//! is named `densest_..._t<NN>.hgr`, parsed from the filename.

use std::env;
use std::fs;
use std::process;

use hues::model::HuboModel;

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut input: Option<String> = None;
    let mut output: Option<String> = None;
    let mut t: Option<usize> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--t" | "-t" => {
                i += 1;
                t = args.get(i).and_then(|v| v.parse().ok());
                if t.is_none() {
                    eprintln!("--t requires a positive integer");
                    process::exit(1);
                }
            }
            other => {
                if input.is_none() { input = Some(other.to_string()); }
                else if output.is_none() { output = Some(other.to_string()); }
                else { eprintln!("unexpected positional arg: {other}"); process::exit(1); }
            }
        }
        i += 1;
    }

    let input = input.unwrap_or_else(|| {
        eprintln!("Usage: {} <input.hgr> [output.hubo] [--t <t>]", args[0]);
        process::exit(1)
    });

    if t.is_none() {
        if let Some(parsed) = parse_t_from_filename(&input) {
            t = Some(parsed);
        }
    }
    let t = t.unwrap_or_else(|| {
        eprintln!("missing target size t (use --t <t> or include _t<NN> in the filename)");
        process::exit(1)
    });

    let output = output.unwrap_or_else(|| {
        let stem = input.strip_suffix(".hgr").unwrap_or(&input);
        format!("{stem}.hubo")
    });

    let raw = fs::read_to_string(&input).unwrap_or_else(|e| {
        eprintln!("Error reading {input}: {e}");
        process::exit(1);
    });

    let mut n: Option<usize> = None;
    let mut k: Option<usize> = None;
    let mut edges: Vec<Vec<usize>> = Vec::new();

    for raw_line in raw.lines() {
        let line = raw_line.trim();
        if line.is_empty() { continue; }
        let toks: Vec<&str> = line.split_whitespace().collect();
        if toks[0] == "p" {
            if toks.len() < 4 { eprintln!("malformed header in {input}"); process::exit(1); }
            n = toks[2].parse().ok();
            k = toks[4.min(toks.len() - 1)].parse().ok();
            // standard form: "p dsg <n> <m> <k>"
            if toks.len() >= 5 {
                k = toks[4].parse().ok();
            }
        } else {
            let edge: Vec<usize> = toks
                .iter()
                .map(|s| s.parse::<usize>().unwrap_or_else(|_| {
                    eprintln!("non-integer vertex id: {s}");
                    process::exit(1)
                }) - 1)
                .collect();
            edges.push(edge);
        }
    }

    let n = n.unwrap_or_else(|| { eprintln!("missing n in {input}"); process::exit(1) });
    let k = k.unwrap_or(0);
    let actual_m = edges.len();
    let penalty = (actual_m + 1) as f64;

    if t < 1 || t > n {
        eprintln!("t must satisfy 1 <= t <= n");
        process::exit(1);
    }

    let mut model = HuboModel::binary(n)
        .with_meta("problem", "DensestSubhypergraph")
        .with_meta("n_vertices", &n.to_string())
        .with_meta("n_edges", &actual_m.to_string())
        .with_meta("edge_order", &k.to_string())
        .with_meta("target_size", &t.to_string())
        .with_meta("penalty", &(actual_m + 1).to_string());

    for e in &edges {
        model = model.add_term(e, -1.0);
    }

    let t_f = t as f64;
    for v in 0..n {
        model = model.add_term(&[v], penalty * (1.0 - 2.0 * t_f));
    }
    for u in 0..n {
        for v in (u + 1)..n {
            model = model.add_term(&[u, v], 2.0 * penalty);
        }
    }

    let instance = model.build();
    instance.write_to_file(&output).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("HUBO written to {output}  (n={n}  m={actual_m}  k={k}  t={t})");
}

fn parse_t_from_filename(path: &str) -> Option<usize> {
    // accept "_t<NN>" anywhere in the basename
    let base = path.rsplit('/').next().unwrap_or(path);
    let bytes = base.as_bytes();
    let mut idx = 0;
    while idx + 1 < bytes.len() {
        if (bytes[idx] == b'_' || idx == 0) && (bytes[idx + 1] == b't' || (idx == 0 && bytes[0] == b't')) {
            let start = if bytes[idx] == b'_' { idx + 2 } else { idx + 1 };
            let mut end = start;
            while end < bytes.len() && bytes[end].is_ascii_digit() {
                end += 1;
            }
            if end > start {
                if let Ok(n) = base[start..end].parse() {
                    return Some(n);
                }
            }
        }
        idx += 1;
    }
    None
}
