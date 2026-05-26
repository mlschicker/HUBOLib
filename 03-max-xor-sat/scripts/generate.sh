#!/usr/bin/env bash
# Phase 1 — generate RAW Max-XOR-k-SAT instances (.xorsat).
#
# Grid: k ∈ {4,5,6} × n ∈ {30,…,60} step 5 × m ∈ {n, 4n}  (42 instances).

set -euo pipefail
shopt -s nullglob

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPTS_DIR/.." && pwd)"
ROOT_DIR="$(cd "$REPO_DIR/.." && pwd)"
. "$ROOT_DIR/misc/scripts/_lib.sh"

PROJECT="$SCRIPTS_DIR/max_xor_sat_gen"
cargo_build_at "$PROJECT"
BIN="$PROJECT/target/release/max_xor_sat_gen"

OUT_DIR="$REPO_DIR/instances"
mkdir -p "$OUT_DIR"

# Fields: n m k seed
specs=(
  # k=4
  "30  30 4  1"  "30 120 4  2"  "35  35 4  3"  "35 140 4  4"
  "40  40 4  5"  "40 160 4  6"  "45  45 4  7"  "45 180 4  8"
  "50  50 4  9"  "50 200 4 10"  "55  55 4 11"  "55 220 4 12"
  "60  60 4 13"  "60 240 4 14"
  # k=5
  "30  30 5 15"  "30 120 5 16"  "35  35 5 17"  "35 140 5 18"
  "40  40 5 19"  "40 160 5 20"  "45  45 5 21"  "45 180 5 22"
  "50  50 5 23"  "50 200 5 24"  "55  55 5 25"  "55 220 5 26"
  "60  60 5 27"  "60 240 5 28"
  # k=6
  "30  30 6 29"  "30 120 6 30"  "35  35 6 31"  "35 140 6 32"
  "40  40 6 33"  "40 160 6 34"  "45  45 6 35"  "45 180 6 36"
  "50  50 6 37"  "50 200 6 38"  "55  55 6 39"  "55 220 6 40"
  "60  60 6 41"  "60 240 6 42"
)

for spec in "${specs[@]}"; do
  read -r n m k seed <<<"$spec"
  name="max_xor_n$(pad 3 "$n")_m$(pad 3 "$m")_k$(pad 2 "$k")_s$(pad 2 "$seed").xorsat"
  run_if_missing "$BIN" "$OUT_DIR/$name" "$n" "$m" "$k" -- "$seed"
done

total=$(find "$OUT_DIR" -maxdepth 1 -name '*.xorsat' | wc -l | tr -d ' ')
printf '03-max-xor-sat/instances: total=%d\n' "$total"
