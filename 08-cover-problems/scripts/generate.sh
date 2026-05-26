#!/usr/bin/env bash
# Phase 1 — verify external Hitting-Set instances are present.
#
# Unlike the other families, the .hgr files for this benchmark are NOT
# generated here. They are pulled in from the PACE 2025 challenge and live
# pre-staged in ../instances/. This script only checks that the expected
# set is present; the conversion to HUBO is in ../models/hubo/generate.sh.

set -euo pipefail
shopt -s nullglob

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPTS_DIR/.." && pwd)"

INST_DIR="$REPO_DIR/instances"
mkdir -p "$INST_DIR"

count=$(find "$INST_DIR" -maxdepth 1 -name '*.hgr' | wc -l | tr -d ' ')
if [[ "$count" -eq 0 ]]; then
  echo "warning: $INST_DIR contains no .hgr files." >&2
  echo "         PACE 2025 inputs must be staged manually." >&2
  exit 0
fi

printf '08-cover-problems/instances: external .hgr present, total=%d (not regenerated)\n' "$count"
