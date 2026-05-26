//! LABS — RAW instance generator.
//!
//! LABS is deterministic given the sequence length L, so the raw "instance"
//! is just the length parameter.
//!
//! Raw format:
//!
//! ```text
//! LABS 1
//! L <length>
//! ```

use std::env;
use std::fs;
use std::process;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: {} <L> [output.labs]", args[0]);
        process::exit(1);
    }

    let l: usize = args[1].parse().unwrap_or_else(|_| {
        eprintln!("L must be a positive integer");
        process::exit(1);
    });

    let output = if args.len() >= 3 {
        args[2].clone()
    } else {
        format!("labs_L{l:03}.labs")
    };

    let out = format!("LABS 1\nL {l}\n");
    fs::write(&output, out).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("LABS raw written to {output}  (L={l})");
}
