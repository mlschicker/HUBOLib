#!/usr/bin/env bash
# Phase 1 — generate RAW Costas-array parameter files.
#
# Grid: n ∈ {5,6,7,8,9,10}  (6 deterministic instances).

set -euo pipefail
shopt -s nullglob

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPTS_DIR/.." && pwd)"
ROOT_DIR="$(cd "$REPO_DIR/.." && pwd)"
. "$ROOT_DIR/misc/scripts/_lib.sh"

PROJECT="$SCRIPTS_DIR/costas_gen"
cargo_build_at "$PROJECT"
BIN="$PROJECT/target/release/costas_gen"

OUT_DIR="$REPO_DIR/instances"
mkdir -p "$OUT_DIR"

for n in 5 6 7 8 9 10; do
  name="costas_n$(pad 2 "$n").costas"
  run_if_missing "$BIN" "$OUT_DIR/$name" "$n"
done

total=$(find "$OUT_DIR" -maxdepth 1 -name '*.costas' | wc -l | tr -d ' ')
printf '06-costas-arrays/instances: total=%d\n' "$total"
