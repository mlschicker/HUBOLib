#!/bin/bash
#SBATCH --job-name=hues_scaling
#SBATCH --constraint=Gold6338
#SBATCH --exclusive
#SBATCH --time=01:00:00
#SBATCH --output=logs/slurm_%A_%a.out
#SBATCH --error=logs/slurm_%A_%a.err
#SBATCH --nodelist=htc-cmp[126,127,130,134,135,136,143,144,145,146,147,148]
#SBATCH --nodes=1
#SBATCH --partition=big
#
# HUES parallel-BnB scaling study.
#
# For each anchor instance listed in $ANCHORS, runs hues once per thread
# count in $THREAD_COUNTS. Each (instance, threads) pair becomes one SLURM
# array task. --exclusive + --constraint=Gold6342 keeps the hardware
# identical across all runs so wall-clock comparisons are valid.
#
# Usage:
#   # 1. dry-run to generate the tasklist and see how many tasks:
#   ./run_hues_scaling.sh
#   # 2. submit the printed sbatch command:
#   sbatch --array=0-N%K ./run_hues_scaling.sh

set -euo pipefail

# --- Configuration ----------------------------------------------------------
SCRIPT_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
ANCHORS="${ANCHORS:-$SCRIPT_DIR/misc/metrics/hues_scaling_anchors.tsv}"
THREAD_COUNTS="${THREAD_COUNTS:-1 2 4 8 16 32 64 96}"
TIME_LIMIT="${TIME_LIMIT:-1800}"
OUT_DIR="${OUT_DIR:-$SCRIPT_DIR/misc/metrics/hues_scaling}"
TASKLIST="${TASKLIST:-$OUT_DIR/tasklist2.tsv}"
HUES_PATH="${HUES_PATH:-/scratch/htc/mschicker/projects/hues/target/release/hues}"
# ----------------------------------------------------------------------------

LOG_DIR="$OUT_DIR/logs"
SOL_DIR="$OUT_DIR/solutions"
mkdir -p logs "$OUT_DIR" "$LOG_DIR" "$SOL_DIR"

# Build the tasklist deterministically. Each line: "<inst_abs_path>\t<threads>".
build_tasklist() {
    if [[ ! -f "$ANCHORS" ]]; then
        echo "error: ANCHORS file not found: $ANCHORS" >&2
        exit 1
    fi
    : > "$TASKLIST"
    while IFS= read -r line; do
        # strip CR, comments, and blanks
        line="${line%%#*}"
        line="${line//$'\r'/}"
        line="${line## }"; line="${line%% }"
        [[ -z "$line" ]] && continue
        # resolve to absolute path
        if [[ "$line" = /* ]]; then
            inst="$line"
        else
            inst="$SCRIPT_DIR/$line"
        fi
        if [[ ! -f "$inst" ]]; then
            echo "error: instance file missing: $inst" >&2
            exit 1
        fi
        for t in $THREAD_COUNTS; do
            printf '%s\t%s\n' "$inst" "$t" >> "$TASKLIST"
        done
    done < "$ANCHORS"
}

if [[ -z "${SLURM_ARRAY_TASK_ID:-}" ]]; then
    build_tasklist
    N=$(wc -l < "$TASKLIST")
    echo "Anchors file: $ANCHORS"
    echo "Thread counts: $THREAD_COUNTS"
    echo "Time limit: $TIME_LIMIT s"
    echo "Tasklist: $TASKLIST ($N tasks)"
    echo
    echo "Submit with:  sbatch --array=0-$((N-1))%<concurrent_limit> $0"
    exit 0
fi

# --- Per-task execution -----------------------------------------------------
if [[ ! -f "$TASKLIST" ]]; then
    build_tasklist
fi

IDX=$((SLURM_ARRAY_TASK_ID + 1))
LINE=$(sed -n "${IDX}p" "$TASKLIST")
if [[ -z "$LINE" ]]; then
    echo "error: empty line at task index $SLURM_ARRAY_TASK_ID" >&2
    exit 1
fi
HUBO_FILE=$(printf '%s' "$LINE" | cut -f1)
THREADS=$(printf '%s' "$LINE" | cut -f2)
BASE=$(basename "$HUBO_FILE" .hubo)
TAG="${BASE}_t$(printf '%03d' "$THREADS")"
SOL_FILE="$SOL_DIR/${TAG}.sol"
LOG_FILE="$LOG_DIR/${TAG}.log"

echo "Host:       $(hostname)"
echo "CPU model:  $(lscpu | grep 'Model name' | sed 's/Model name:[[:space:]]*//')"
echo "Instance:   $HUBO_FILE"
echo "Threads:    $THREADS"
echo "Time limit: $TIME_LIMIT s"
echo "Started:    $(date -Iseconds)"

"$HUES_PATH" \
    -t "$TIME_LIMIT" \
    --bnb-threads "$THREADS" \
    -l "$LOG_FILE" \
    -s "$SOL_FILE" \
    "$HUBO_FILE"

echo "Finished:   $(date -Iseconds)"
