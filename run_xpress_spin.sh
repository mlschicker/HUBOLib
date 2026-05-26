#!/bin/bash
#SBATCH --job-name=xpress_bench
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
THREADS="${SLURM_CPUS_ON_NODE:--1}"      # -1 = let Xpress decide
PYTHON="${PYTHON:-/scratch/opt/mschicker/miniconda3/bin/python}"   # env that ships the xpress module
SCRIPT_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
RUNNER="${RUNNER:-${SCRIPT_DIR}/misc/scripts/xpress_nl_spin.py}"
# ----------------------------------------------------------------------------

# ~/.bashrc on this cluster exports LD_LIBRARY_PATH=/software/opt-sw/xpress9.0.2/lib/:...
# That system-wide Xpress can shadow the libxprs.so bundled with the Python wheel
# and trigger spurious "license only authorizes up to release 9.8" errors.
# Drop the xpress9.0.2 entry so the wheel's own libs win.
LD_LIBRARY_PATH=$(echo "${LD_LIBRARY_PATH:-}" | tr ':' '\n' | grep -v '/software/opt-sw/xpress' | paste -sd: -)
export LD_LIBRARY_PATH
unset XPRESS_DIR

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

ARGS=(
    "$HUBO_FILE"
    --time-limit "$TIME_LIMIT"
    --log "$LOG_FILE"
    --sol "$SOL_FILE"
)
# Only pass --threads when we actually got a positive count; "-1" would error out.
if [[ "$THREADS" =~ ^[0-9]+$ ]]; then
    ARGS+=(--threads "$THREADS")
fi

"$PYTHON" "$RUNNER" "${ARGS[@]}"

echo "Finished:   $(date -Iseconds)"
