#!/usr/bin/env bash
# Phase 1 — generate RAW random-HUBO instances (.rhubo).
#
# Grid: k ∈ {2,3,4,5} × n ∈ {30,40,50,60} × m = 2n  (16 instances).

set -euo pipefail
shopt -s nullglob

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPTS_DIR/.." && pwd)"
ROOT_DIR="$(cd "$REPO_DIR/.." && pwd)"
. "$ROOT_DIR/misc/scripts/_lib.sh"

PROJECT="$SCRIPTS_DIR/random_hubo_gen"
cargo_build_at "$PROJECT"
BIN="$PROJECT/target/release/random_hubo_gen"

OUT_DIR="$REPO_DIR/instances"
mkdir -p "$OUT_DIR"

# Fields: n m k seed
specs=(
  # k=2
  "30  60 2  1"  "40  80 2  2"  "50 100 2  3"  "60 120 2  4"
  # k=3
  "30  60 3  5"  "40  80 3  6"  "50 100 3  7"  "60 120 3  8"
  # k=4
  "30  60 4  9"  "40  80 4 10"  "50 100 4 11"  "60 120 4 12"
  # k=5
  "30  60 5 13"  "40  80 5 14"  "50 100 5 15"  "60 120 5 16"
)

for spec in "${specs[@]}"; do
  read -r n m k seed <<<"$spec"
  name="random_hubo_n$(pad 3 "$n")_m$(pad 3 "$m")_k$(pad 2 "$k")_s$(pad 2 "$seed").rhubo"
  run_if_missing "$BIN" "$OUT_DIR/$name" "$n" "$m" "$k" -- "$seed"
done

total=$(find "$OUT_DIR" -maxdepth 1 -name '*.rhubo' | wc -l | tr -d ' ')
printf '09-random-hubo/instances: total=%d\n' "$total"
