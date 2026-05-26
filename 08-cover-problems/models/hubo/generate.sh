#!/usr/bin/env bash
# Phase 2 — convert .hgr → binary HUBO .hubo (Hitting Set penalty form).

set -euo pipefail
shopt -s nullglob

MODEL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$MODEL_DIR/../.." && pwd)"
ROOT_DIR="$(cd "$REPO_DIR/.." && pwd)"
. "$ROOT_DIR/misc/scripts/_lib.sh"

PROJECT="$MODEL_DIR/hs_to_hubo"
cargo_build_at "$PROJECT"
BIN="$PROJECT/target/release/hs_to_hubo"

RAW_DIR="$REPO_DIR/instances"
OUT_DIR="$MODEL_DIR/instances"
mkdir -p "$OUT_DIR"

convert_all "$BIN" "$RAW_DIR" hgr "$OUT_DIR"

total=$(find "$OUT_DIR" -maxdepth 1 -name '*.hubo' | wc -l | tr -d ' ')
printf '08-cover-problems/models/hubo: total=%d\n' "$total"
