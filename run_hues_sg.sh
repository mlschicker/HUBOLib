#!/bin/bash
#SBATCH --job-name=scip_bench
#SBATCH --constraint=Gold6342
#SBATCH --exclusive
#SBATCH --time=00:40:00
#SBATCH --output=logs/slurm_%A_%a.out
#SBATCH --error=logs/slurm_%A_%a.err
#SBATCH --nodelist=htc-cmp[505-532]
#SBATCH --nodes=1
#SBATCH --partition=big

# --- Configuration ----------------------------------------------------------
HUBO_DIR="${HUBO_DIR:-./instances}"      # directory with .hubo files
OUT_DIR="${OUT_DIR:-./results}"          # where solutions and logs go
SOL_DIR="${OUT_DIR}/solutions"
LOG_DIR="${OUT_DIR}/logs"
TIME_LIMIT="${TIME_LIMIT:-1800}"         # seconds
THREADS="${SLURM_CPUS_ON_NODE:-16}"       # SCIP is sequential by default
SCRIPT_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
HUES_PATH="/scratch/htc/mschicker/projects/hues/target/release/hues"
# ----------------------------------------------------------------------------

mkdir -p "$OUT_DIR" logs "$SOL_DIR" "$LOG_DIR"

# Build the file list deterministically (sorted) so array indices are stable
mapfile -t FILES < <(find "$HUBO_DIR" -maxdepth 1 -name '*.hubo' | sort)
N=${#FILES[@]}

if [[ -z "$SLURM_ARRAY_TASK_ID" ]]; then
    echo "Found $N .hubo files in $HUBO_DIR"
    echo "Submit with:  sbatch --array=0-$((N-1))%<concurrent_limit> $0"
    exit 0
fi

HUBO_FILE="${FILES[$SLURM_ARRAY_TASK_ID]}"
BASE=$(basename "$HUBO_FILE" .hubo)
SOL_FILE="${SOL_DIR}/${BASE}.sol"
LOG_FILE="${LOG_DIR}/${BASE}.log"

echo "Host:       $(hostname)"
echo "CPU model:  $(lscpu | grep 'Model name' | sed 's/Model name:[[:space:]]*//')"
echo "Instance:   $HUBO_FILE"
echo "Time limit: $TIME_LIMIT s"
echo "Threads:    $THREADS"
echo "Started:    $(date -Iseconds)"

"$HUES_PATH" \
    -t "$TIME_LIMIT" \
    --bnb-lb-method sg \
    --bnb-subgrad-max-iter 1024 \
    --bnb-threads "$THREADS" \
    -l "$LOG_FILE" \
    -s "$SOL_FILE" \
    "$HUBO_FILE" 

echo "Finished:   $(date -Iseconds)"
