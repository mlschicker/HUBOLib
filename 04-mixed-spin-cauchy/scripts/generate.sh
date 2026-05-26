#!/usr/bin/env bash
# Phase 1 — generate RAW mixed-degree Cauchy spin-glass instances (.cspin).
#
# Each instance picks per-term degrees uniformly from [k_min, k_max] and
# samples each coupling from a standard Cauchy distribution truncated to
# [-100, 100]. Conversion to HUBO is done by ../models/spin/generate.sh.
#
# Grid: 4 degree ranges × n ∈ {30,40,50,60} × m = 4n  (16 instances).

set -euo pipefail
shopt -s nullglob

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPTS_DIR/.." && pwd)"
ROOT_DIR="$(cd "$REPO_DIR/.." && pwd)"
. "$ROOT_DIR/misc/scripts/_lib.sh"

PROJECT="$SCRIPTS_DIR/cauchy_spin_gen"
cargo_build_at "$PROJECT"
BIN="$PROJECT/target/release/cauchy_spin_gen"

OUT_DIR="$REPO_DIR/instances"
mkdir -p "$OUT_DIR"

# Fields: n m k_min k_max seed
specs=(
  # k ∈ [1,3]
  "30 120 1 3  1"  "40 160 1 3  2"  "50 200 1 3  3"  "60 240 1 3  4"
  # k ∈ [2,4]
  "30 120 2 4  5"  "40 160 2 4  6"  "50 200 2 4  7"  "60 240 2 4  8"
  # k ∈ [3,5]
  "30 120 3 5  9"  "40 160 3 5 10"  "50 200 3 5 11"  "60 240 3 5 12"
  # k ∈ [4,6]
  "30 120 4 6 13"  "40 160 4 6 14"  "50 200 4 6 15"  "60 240 4 6 16"
)

for spec in "${specs[@]}"; do
  read -r n m kmin kmax seed <<<"$spec"
  name="cauchy_spin_n$(pad 3 "$n")_m$(pad 3 "$m")_k${kmin}-${kmax}_s$(pad 2 "$seed").cspin"
  run_if_missing "$BIN" "$OUT_DIR/$name" "$n" "$m" "$kmin" "$kmax" -- "$seed"
done

total=$(find "$OUT_DIR" -maxdepth 1 -name '*.cspin' | wc -l | tr -d ' ')
printf '04-mixed-spin-cauchy/instances: total=%d\n' "$total"
