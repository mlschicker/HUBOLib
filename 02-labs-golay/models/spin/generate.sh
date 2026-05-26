#!/usr/bin/env bash
# Phase 2 — build spin HUSO encodings from RAW .labs and .golay files.

set -euo pipefail
shopt -s nullglob

MODEL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$MODEL_DIR/../.." && pwd)"
ROOT_DIR="$(cd "$REPO_DIR/.." && pwd)"
. "$ROOT_DIR/misc/scripts/_lib.sh"

LABS_PROJ="$MODEL_DIR/labs_to_hubo"
GOLAY_PROJ="$MODEL_DIR/golay_to_hubo"
cargo_build_at "$LABS_PROJ"
cargo_build_at "$GOLAY_PROJ"
LABS_BIN="$LABS_PROJ/target/release/labs_to_hubo"
GOLAY_BIN="$GOLAY_PROJ/target/release/golay_to_hubo"

RAW_DIR="$REPO_DIR/instances"
OUT_DIR="$MODEL_DIR/instances"
mkdir -p "$OUT_DIR"

echo "labs:"
convert_all "$LABS_BIN" "$RAW_DIR" labs "$OUT_DIR"
echo "golay:"
convert_all "$GOLAY_BIN" "$RAW_DIR" golay "$OUT_DIR"

total=$(find "$OUT_DIR" -maxdepth 1 -name '*.hubo' | wc -l | tr -d ' ')
printf '02-labs-golay/models/spin: total=%d\n' "$total"
