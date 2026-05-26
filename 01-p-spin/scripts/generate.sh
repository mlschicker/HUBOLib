#!/usr/bin/env bash
# Phase 1 — generate RAW p-spin instances (.pspin).
#
# Grid: p ∈ {3,4,5,6} × n ∈ {25,30,…,60} × m = 3n   (32 instances).
# Couplings are i.i.d. N(0,1) Gaussians.

set -euo pipefail
shopt -s nullglob

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPTS_DIR/.." && pwd)"
ROOT_DIR="$(cd "$REPO_DIR/.." && pwd)"
. "$ROOT_DIR/misc/scripts/_lib.sh"

PROJECT="$SCRIPTS_DIR/pspin_gen"
cargo_build_at "$PROJECT"
BIN="$PROJECT/target/release/pspin_gen"

OUT_DIR="$REPO_DIR/instances"
mkdir -p "$OUT_DIR"

# Fields: n p m seed
specs=(
  # p=3
  "25 3  75  1"   "30 3  90  2"   "35 3 105  3"   "40 3 120  4"
  "45 3 135  5"   "50 3 150  6"   "55 3 165  7"   "60 3 180  8"
  # p=4
  "25 4  75  9"   "30 4  90 10"   "35 4 105 11"   "40 4 120 12"
  "45 4 135 13"   "50 4 150 14"   "55 4 165 15"   "60 4 180 16"
  # p=5
  "25 5  75 17"   "30 5  90 18"   "35 5 105 19"   "40 5 120 20"
  "45 5 135 21"   "50 5 150 22"   "55 5 165 23"   "60 5 180 24"
  # p=6
  "25 6  75 25"   "30 6  90 26"   "35 6 105 27"   "40 6 120 28"
  "45 6 135 29"   "50 6 150 30"   "55 6 165 31"   "60 6 180 32"
)

for spec in "${specs[@]}"; do
  read -r n p m seed <<<"$spec"
  name="pspin_n$(pad 3 "$n")_p$(pad 2 "$p")_m$(pad 3 "$m")_s$(pad 2 "$seed").pspin"
  run_if_missing "$BIN" "$OUT_DIR/$name" "$n" "$p" "$m" -- "$seed"
done

total=$(find "$OUT_DIR" -maxdepth 1 -name '*.pspin' | wc -l | tr -d ' ')
printf '01-p-spin/instances: total=%d\n' "$total"
