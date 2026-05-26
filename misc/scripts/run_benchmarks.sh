#!/usr/bin/env bash
#
# Benchmark runner for HUBOLib problems.
#
# Usage:
#   ./run_benchmarks.sh [hues_root]
#
# Environment variables:
#   PROBLEM_REPOS   - Comma-separated list of problems to benchmark (default: all)
#                     Available: 01-labs, 02-maxcut, 03-partition, 04-random-spin,
#                     05-random-bin, 06-hitting-set, 07-dominating-set, 08-p-spin,
#                     09-hopfield-network, 10-boltzmann-machine, 11-markov-random-field
#   TIME_LIMIT      - Time limit per instance in seconds (default: 30)
#   SOLVERS         - Comma-separated list of solvers (default: bnb,sa,tabu)
#   SEED            - Random seed for solvers (default: 42)
#   RESTARTS        - Number of restarts for metaheuristics (default: 5)
#
# Examples:
#   # Benchmark all problems with defaults
#   ./run_benchmarks.sh /path/to/hues
#
#   # Benchmark only 08-p-spin and 02-maxcut with 60s time limit
#   PROBLEM_REPOS=08-p-spin,02-maxcut TIME_LIMIT=60 ./run_benchmarks.sh /path/to/hues
#
#   # Benchmark 08-p-spin with only tabu solver and 5s time limit
#   PROBLEM_REPOS=08-p-spin SOLVERS=tabu TIME_LIMIT=5 ./run_benchmarks.sh /path/to/hues
#

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
HUES_ROOT="${1:-/home/malu/projects/hues}"
HUES_ROOT="$(cd "$HUES_ROOT" && pwd)"
PROBLEM_REPOS="${PROBLEM_REPOS:-all}"
TIME_LIMIT="${TIME_LIMIT:-30}"
SOLVERS="${SOLVERS:-bnb,sa,tabu}"
SEED="${SEED:-42}"
RESTARTS="${RESTARTS:-5}"

METRICS_CSV="$ROOT_DIR/misc/metrics/instance_metrics.csv"
OUT_CSV="$ROOT_DIR/misc/metrics/benchmark_results.csv"

if [[ ! -f "$METRICS_CSV" ]]; then
  echo "missing $METRICS_CSV; run scripts/collect_metrics.py first"
  exit 1
fi

IFS=',' read -ra SOLVER_LIST <<< "$SOLVERS"

# Parse selected problems
if [[ "$PROBLEM_REPOS" == "all" ]]; then
  PROBLEM_ARRAY=(01-labs 02-maxcut 03-partition 04-random-spin 05-random-bin 06-hitting-set 07-dominating-set 08-p-spin 09-hopfield-network 10-boltzmann-machine 11-markov-random-field)
else
  IFS=',' read -ra PROBLEM_ARRAY <<< "$PROBLEM_REPOS"
fi

pushd "$HUES_ROOT" >/dev/null
cargo build --release --quiet
BIN="./target/release/hues"

SCIP_LIB=$(find "$HUES_ROOT/target/release/build" -path '*/scip_install/lib' -type d 2>/dev/null | head -1)
if [[ -n "${SCIP_LIB:-}" ]]; then
  export LD_LIBRARY_PATH="${SCIP_LIB}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
popd >/dev/null

extract() {
  local key="$1" text="$2"
  echo "$text" | sed -n "s/^.*${key}\s*:\s*//p" | head -1
}

join_metric_field() {
  local rel_path="$1" col="$2"
  awk -F, -v path="$rel_path" -v col="$col" '
    NR==1 {
      for (i=1; i<=NF; i++) {
        gsub(/\r/, "", $i)
        if ($i==col) c=i
      }
      next
    }
    {
      for (i=1; i<=NF; i++) gsub(/\r/, "", $i)
    }
    $NF==path { if (c>0) { print $c; exit } }
  ' "$METRICS_CSV"
}

join_metric_field_and_repo() {
  local rel_path="$1" repo="$2" col="$3"
  awk -F, -v path="$rel_path" -v repo="$repo" -v col="$col" '
    NR==1 {
      for (i=1; i<=NF; i++) {
        gsub(/\r/, "", $i)
        if ($i==col) c=i
        if ($i=="problem_repo") r=i
      }
      next
    }
    {
      for (i=1; i<=NF; i++) gsub(/\r/, "", $i)
    }
    $NF==path && (r==0 || $r==repo) { if (c>0) { print $c; exit } }
  ' "$METRICS_CSV"
}

mkdir -p "$ROOT_DIR/misc/metrics"
echo "instance,problem_repo,solver,status,objective,best_bound,time_s,var_type,n_vars,n_terms,max_degree,density" > "$OUT_CSV"

# Collect all instances from selected problem directories
declare -a INSTANCES
for problem in "${PROBLEM_ARRAY[@]}"; do
  inst_dir="$ROOT_DIR/$problem/instances"
  if [[ -d "$inst_dir" ]]; then
    while IFS= read -r inst; do
      INSTANCES+=("$inst")
    done < <(find "$inst_dir" -name '*.hubo' -type f | sort)
  fi
done

for inst in "${INSTANCES[@]}"; do
  # Extract repo name from path (e.g., 08-p-spin from ...08-p-spin/instances/...)
  repo="$(echo "$inst" | sed 's|.*/\([0-9][0-9]-[^/]*\)/instances/.*|\1|')"

  # Relative path for metrics lookup (use full relative path from ROOT_DIR)
  rel="${inst#"$ROOT_DIR"/}"

  var_type=$(join_metric_field_and_repo "$rel" "$repo" "var_type")
  n_vars=$(join_metric_field_and_repo "$rel" "$repo" "n_vars")
  n_terms=$(join_metric_field_and_repo "$rel" "$repo" "n_terms")
  max_degree=$(join_metric_field_and_repo "$rel" "$repo" "max_degree")
  density=$(join_metric_field_and_repo "$rel" "$repo" "density")

  for solver in "${SOLVER_LIST[@]}"; do
    cmd=("$HUES_ROOT/target/release/hues" "$inst" --solver "$solver" -t "$TIME_LIMIT" -v error --scip-verbosity 0)
    case "$solver" in
      sa) cmd+=(--sa-seed "$SEED" --sa-restarts "$RESTARTS") ;;
      tabu) cmd+=(--tabu-seed "$SEED" --tabu-restarts "$RESTARTS") ;;
    esac

    if output=$("${cmd[@]}" 2>&1); then :; fi

    status=$(extract "status" "$output")
    objective=$(extract "objective" "$output")
    best_bound=$(extract "best bound" "$output")
    rtime=$(extract "time" "$output")

    : "${status:=error}"
    : "${objective:=n/a}"
    : "${best_bound:=n/a}"
    : "${rtime:=n/a}"

    echo "${rel},${repo},${solver},${status},${objective},${best_bound},${rtime},${var_type},${n_vars},${n_terms},${max_degree},${density}" >> "$OUT_CSV"
  done
done

echo "wrote $OUT_CSV"