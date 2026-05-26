//! Costas array — RAW instance generator.
//!
//! Deterministic given the order n; the raw "instance" is just the size
//! parameter.
//!
//! ```text
//! COSTAS 1
//! N <n>
//! ```

use std::env;
use std::fs;
use std::process;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: {} <n> [output.costas]", args[0]);
        process::exit(1);
    }

    let n: usize = args[1].parse().unwrap_or_else(|_| {
        eprintln!("n must be a positive integer");
        process::exit(1);
    });
    if n < 2 {
        eprintln!("n must be at least 2");
        process::exit(1);
    }

    let output = if args.len() >= 3 {
        args[2].clone()
    } else {
        format!("costas_n{n:02}.costas")
    };

    let out = format!("COSTAS 1\nN {n}\n");
    fs::write(&output, out).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("Costas raw written to {output}  (n={n})");
}
