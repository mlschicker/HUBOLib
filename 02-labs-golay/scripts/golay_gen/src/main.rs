//! Golay-pair — RAW instance generator.
//!
//! Deterministic given the sequence length L; the raw format is a trivial
//! parameter file.
//!
//! ```text
//! GOLAY 1
//! L <length>
//! ```

use std::env;
use std::fs;
use std::process;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: {} <L> [output.golay]", args[0]);
        process::exit(1);
    }

    let l: usize = args[1].parse().unwrap_or_else(|_| {
        eprintln!("L must be a positive integer");
        process::exit(1);
    });

    let output = if args.len() >= 3 {
        args[2].clone()
    } else {
        format!("golay_L{l:03}.golay")
    };

    let out = format!("GOLAY 1\nL {l}\n");
    fs::write(&output, out).unwrap_or_else(|e| {
        eprintln!("Error writing {output}: {e}");
        process::exit(1);
    });

    eprintln!("Golay raw written to {output}  (L={l})");
}
