#!/bin/bash
#SBATCH --job-name=umap_landscape
#SBATCH --constraint=Gold6338
#SBATCH --time=02:00:00
#SBATCH --exclusive
#SBATCH --output=logs/slurm_%A_%a.out
#SBATCH --error=logs/slurm_%A_%a.err
#SBATCH --nodelist=htc-cmp[126,127,130,134,135,136,143,144,145,146,147,148]
#SBATCH --nodes=1
#SBATCH --partition=big
#
# UMAP solutions-landscape figure, one slurm array task per selected instance.
#
# Each task enumerates (or samples, for cover problems) the solution space of
# one .hubo, finds local + global minima, and writes the figure to
# misc/plots/instance_overview/03_umap_<stem>.pdf. Enumeration uses the
# bit-packed evaluator with one worker per physical core (--exclusive +
# Gold6338 = 32C/64T per node, ~2-3 min for n=30 BIN).
#
# Usage:
#   # 1. dry-run to generate tasklist and see how many tasks:
#   ./run_umap_landscape.sh
#   # 2. submit the printed sbatch command:
#   sbatch --array=0-N ./run_umap_landscape.sh

set -euo pipefail

# --- Configuration ----------------------------------------------------------
SCRIPT_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
PYTHON="${PYTHON:-/scratch/opt/mschicker/miniconda3/bin/python}"
TASKLIST="${TASKLIST:-$SCRIPT_DIR/misc/scripts/umap_landscape_tasklist.tsv}"
INSTANCES_PER_CLASS="${INSTANCES_PER_CLASS:-2}"
# /dev/shm is RAM-backed and Gold6338 nodes have plenty; falls back to TMPDIR
# automatically inside hubo.py if it's too small.
export HUBOLIB_TMPDIR="${HUBOLIB_TMPDIR:-/dev/shm}"
# Cap worker count if needed (default = os.cpu_count()).
export HUBOLIB_UMAP_WORKERS="${HUBOLIB_UMAP_WORKERS:-}"
# ----------------------------------------------------------------------------

mkdir -p logs "$(dirname "$TASKLIST")"

build_tasklist() {
    cd "$SCRIPT_DIR"
    "$PYTHON" - <<PYEOF >"$TASKLIST"
import sys
sys.path.insert(0, '.')
from misc.scripts.plot_modules.umap_landscape import list_selected_instances
for path, force_sample in list_selected_instances(instances_per_class=$INSTANCES_PER_CLASS):
    print(f"{path}\t{int(force_sample)}")
PYEOF
}

if [[ -z "${SLURM_ARRAY_TASK_ID:-}" ]]; then
    build_tasklist
    N=$(wc -l < "$TASKLIST")
    echo "Tasklist: $TASKLIST ($N entries)"
    column -t -s$'\t' "$TASKLIST"
    echo
    echo "Submit with:  sbatch --array=0-$((N-1)) $0"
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
INSTANCE=$(printf '%s' "$LINE" | cut -f1)
FORCE_SAMPLE=$(printf '%s' "$LINE" | cut -f2)

echo "Host:            $(hostname)"
echo "CPU model:       $(lscpu | grep 'Model name' | sed 's/Model name:[[:space:]]*//')"
echo "Cores available: $(nproc)"
echo "Instance:        $INSTANCE"
echo "Force sample:    $FORCE_SAMPLE"
echo "HUBOLIB_TMPDIR:  $HUBOLIB_TMPDIR"
echo "Started:         $(date -Iseconds)"

cd "$SCRIPT_DIR"
"$PYTHON" - <<PYEOF
import sys
sys.path.insert(0, '.')
import matplotlib
matplotlib.use('Agg')
from misc.scripts.plot_modules.umap_landscape import plot_umap_landscape

force_sample = bool(int("$FORCE_SAMPLE"))
n_sample = 100_000 if force_sample else 2048
plot_umap_landscape(
    instance_path="$INSTANCE",
    force_sample=force_sample,
    n_sample=n_sample,
    save=True,
)
PYEOF

echo "Finished:        $(date -Iseconds)"
