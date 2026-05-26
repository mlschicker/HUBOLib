#!/bin/bash
#SBATCH --job-name=heur_tts
#SBATCH --constraint=Gold6342
#SBATCH --time=00:10:00
#SBATCH --output=logs/slurm_heur_%A_%a.out
#SBATCH --error=logs/slurm_heur_%A_%a.err
#SBATCH --nodelist=htc-cmp[505-532]
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --partition=big

# Heuristic TTS protocol: per (method, instance), run N_SEEDS independent
# replicas at TIME_LIMIT seconds each, with --cutoff set to the BKS so
# successful runs exit early. Logs are parsed downstream into P_hit / TTS_99
# by misc/scripts/collect_heuristic_tts.py.

set -euo pipefail

SCRIPT_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
TASKLIST="${TASKLIST:-${SCRIPT_DIR}/misc/metrics/heuristic_tasklist.tsv}"
TIME_LIMIT="${TIME_LIMIT:-1}"
N_SEEDS="${N_SEEDS:-30}"
EPSILON="${EPSILON:-1e-4}"

HUES_BIN="${HUES_BIN:-/scratch/htc/mschicker/projects/hues/target/release/hues}"
QBPP_RUNNER_BIN="${QBPP_RUNNER_BIN:-/scratch/htc/mschicker/projects/qbpp_runner/runner}"

mkdir -p logs

if [[ -z "${SLURM_ARRAY_TASK_ID:-}" ]]; then
    N=$(wc -l < "$TASKLIST")
    echo "Tasklist: $TASKLIST has $N tasks"
    echo "Submit with:  sbatch --array=0-$((N-1))%200 $0"
    exit 0
fi

# Pick row $SLURM_ARRAY_TASK_ID (0-indexed) from tasklist
LINE_NO=$((SLURM_ARRAY_TASK_ID + 1))
ROW=$(sed -n "${LINE_NO}p" "$TASKLIST")
if [[ -z "$ROW" ]]; then
    echo "no row at index $SLURM_ARRAY_TASK_ID" >&2
    exit 1
fi

IFS=$'\t' read -r METHOD REPO INSTANCE E_TARGET HUBO_FILE <<< "$ROW"

# E_target + epsilon (heuristic counts as success if obj <= cutoff)
CUTOFF=$(python3 -c "print(f'{float(\"$E_TARGET\") + float(\"$EPSILON\"):.12g}')")

OUT_DIR="${SCRIPT_DIR}/${REPO}/results/heuristics_tts/${METHOD}/logs"
mkdir -p "$OUT_DIR"

echo "Host:        $(hostname)"
echo "Method:      $METHOD"
echo "Instance:    $INSTANCE  ($REPO)"
echo "HUBO:        $HUBO_FILE"
echo "E_target:    $E_TARGET   cutoff = $CUTOFF (eps=$EPSILON)"
echo "Time limit:  $TIME_LIMIT s   seeds: 1..$N_SEEDS"
echo "Out dir:     $OUT_DIR"
echo "Started:     $(date -Iseconds)"

for SEED in $(seq 1 "$N_SEEDS"); do
    SEED_PAD=$(printf "%02d" "$SEED")
    LOG_FILE="${OUT_DIR}/${INSTANCE}_seed${SEED_PAD}.log"
    if [[ -s "$LOG_FILE" ]]; then
        echo "  seed $SEED: log exists, skipping"
        continue
    fi

    case "$METHOD" in
        sa|tabu|pt)
            "$HUES_BIN" \
                --solver "$METHOD" \
                -t "$TIME_LIMIT" \
                "--cutoff=$CUTOFF" \
                "--${METHOD}-seed" "$SEED" \
                -l "$LOG_FILE" \
                "$HUBO_FILE" \
                > /dev/null 2>&1 || true
            ;;
        abs3)
            # qbpp runner has no --cutoff / no seed flag → always full
            # TIME_LIMIT, RNG seeded from time. Drop --sol to skip writing.
            "$QBPP_RUNNER_BIN" "$HUBO_FILE" \
                -t "$TIME_LIMIT" \
                -s abs3 \
                --log "$LOG_FILE" \
                --no-sol \
                > /dev/null 2>&1 || true
            ;;
        *)
            echo "unknown method: $METHOD" >&2
            exit 1
            ;;
    esac
done

echo "Finished:    $(date -Iseconds)"
