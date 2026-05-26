#!/usr/bin/env bash
# Phase 1 — generate RAW LABS and Golay parameter files.
#
# LABS:  L ∈ {20,…,35}        (16 instances → .labs)
# Golay: L ∈ {6,…,15}         (10 instances → .golay)

set -euo pipefail
shopt -s nullglob

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPTS_DIR/.." && pwd)"
ROOT_DIR="$(cd "$REPO_DIR/.." && pwd)"
. "$ROOT_DIR/misc/scripts/_lib.sh"

LABS_PROJ="$SCRIPTS_DIR/labs_gen"
GOLAY_PROJ="$SCRIPTS_DIR/golay_gen"
cargo_build_at "$LABS_PROJ"
cargo_build_at "$GOLAY_PROJ"
LABS_BIN="$LABS_PROJ/target/release/labs_gen"
GOLAY_BIN="$GOLAY_PROJ/target/release/golay_gen"

OUT_DIR="$REPO_DIR/instances"
mkdir -p "$OUT_DIR"

for n in $(seq 20 35); do
  name="labs_L$(pad 3 "$n").labs"
  run_if_missing "$LABS_BIN" "$OUT_DIR/$name" "$n"
done

for l in $(seq 6 15); do
  name="golay_L$(pad 3 "$l").golay"
  run_if_missing "$GOLAY_BIN" "$OUT_DIR/$name" "$l"
done

labs_count=$(find "$OUT_DIR" -maxdepth 1 -name 'labs_*.labs' | wc -l | tr -d ' ')
golay_count=$(find "$OUT_DIR" -maxdepth 1 -name 'golay_*.golay' | wc -l | tr -d ' ')
printf '02-labs-golay/instances: labs=%d  golay=%d\n' "$labs_count" "$golay_count"
