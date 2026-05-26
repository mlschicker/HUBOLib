#!/usr/bin/env bash
# Phase 1 — generate RAW densest-subhypergraph instances (.hgr).
#
# Grid: k ∈ {2,3,4,5} × n ∈ {30,40,50,60} × m = 2n × t ≈ round(0.4·n).
# Each instance has a unique seed; the size parameter t is embedded in the
# filename so the converter can recover it.

set -euo pipefail
shopt -s nullglob

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPTS_DIR/.." && pwd)"
ROOT_DIR="$(cd "$REPO_DIR/.." && pwd)"
. "$ROOT_DIR/misc/scripts/_lib.sh"

PROJECT="$SCRIPTS_DIR/densest_gen"
cargo_build_at "$PROJECT"
BIN="$PROJECT/target/release/densest_gen"

OUT_DIR="$REPO_DIR/instances"
mkdir -p "$OUT_DIR"

# Fields: n m k t seed
specs=(
  # k=2
  "30  60 2 12  1"  "40  80 2 16  2"  "50 100 2 20  3"  "60 120 2 24  4"
  # k=3
  "30  60 3 12  5"  "40  80 3 16  6"  "50 100 3 20  7"  "60 120 3 24  8"
  # k=4
  "30  60 4 12  9"  "40  80 4 16 10"  "50 100 4 20 11"  "60 120 4 24 12"
  # k=5
  "30  60 5 12 13"  "40  80 5 16 14"  "50 100 5 20 15"  "60 120 5 24 16"
)

for spec in "${specs[@]}"; do
  read -r n m k t seed <<<"$spec"
  name="densest_n$(pad 2 "$n")_m$(pad 3 "$m")_k$(pad 2 "$k")_t$(pad 2 "$t").hgr"
  run_if_missing "$BIN" "$OUT_DIR/$name" "$n" "$m" "$k" -- "$seed"
done

total=$(find "$OUT_DIR" -maxdepth 1 -name '*.hgr' | wc -l | tr -d ' ')
printf '07-densest-subhypergraph/instances: total=%d\n' "$total"
