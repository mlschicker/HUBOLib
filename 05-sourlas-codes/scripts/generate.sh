#!/usr/bin/env bash
# Phase 1 — generate RAW Sourlas-code instances (.sourlas).
#
# Grid: N ∈ {30,40,50,60} × K ∈ {3,4,5,6} × p_noise ∈ {0.05, 0.15}
#       M = 3·N         (32 instances; rate R = 1/3).

set -euo pipefail
shopt -s nullglob

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPTS_DIR/.." && pwd)"
ROOT_DIR="$(cd "$REPO_DIR/.." && pwd)"
. "$ROOT_DIR/misc/scripts/_lib.sh"

PROJECT="$SCRIPTS_DIR/sourlas_gen"
cargo_build_at "$PROJECT"
BIN="$PROJECT/target/release/sourlas_gen"

OUT_DIR="$REPO_DIR/instances"
mkdir -p "$OUT_DIR"

# Fields: n m k p seed
specs=(
  # K=3
  "30  90 3 0.050  1"  "40 120 3 0.050  2"  "50 150 3 0.050  3"  "60 180 3 0.050  4"
  "30  90 3 0.150  5"  "40 120 3 0.150  6"  "50 150 3 0.150  7"  "60 180 3 0.150  8"
  # K=4
  "30  90 4 0.050  9"  "40 120 4 0.050 10"  "50 150 4 0.050 11"  "60 180 4 0.050 12"
  "30  90 4 0.150 13"  "40 120 4 0.150 14"  "50 150 4 0.150 15"  "60 180 4 0.150 16"
  # K=5
  "30  90 5 0.050 17"  "40 120 5 0.050 18"  "50 150 5 0.050 19"  "60 180 5 0.050 20"
  "30  90 5 0.150 21"  "40 120 5 0.150 22"  "50 150 5 0.150 23"  "60 180 5 0.150 24"
  # K=6
  "30  90 6 0.050 25"  "40 120 6 0.050 26"  "50 150 6 0.050 27"  "60 180 6 0.050 28"
  "30  90 6 0.150 29"  "40 120 6 0.150 30"  "50 150 6 0.150 31"  "60 180 6 0.150 32"
)

for spec in "${specs[@]}"; do
  read -r n m k p seed <<<"$spec"
  p_tag=$(printf '%04d' "$(awk -v p="$p" 'BEGIN { printf "%d", p*1000 + 0.5 }')")
  name="sourlas_n$(pad 3 "$n")_m$(pad 3 "$m")_k$(pad 2 "$k")_p${p_tag}_s$(pad 2 "$seed").sourlas"
  run_if_missing "$BIN" "$OUT_DIR/$name" "$n" "$m" "$k" "$p" -- "$seed"
done

total=$(find "$OUT_DIR" -maxdepth 1 -name '*.sourlas' | wc -l | tr -d ' ')
printf '05-sourlas-codes/instances: total=%d\n' "$total"
