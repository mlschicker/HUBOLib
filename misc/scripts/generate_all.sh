#!/usr/bin/env bash
# Top-level driver: run the two-phase generation pipeline for every family.
#
# Phase 1 (raw instances): each family's `scripts/generate.sh`
# Phase 2 (HUBO encoding): each family's `models/<encoding>/generate.sh`
#
# Usage:
#   ./misc/scripts/generate_all.sh                       # all families, both phases
#   PROBLEM_REPO=03-max-xor-sat ./misc/scripts/generate_all.sh
#   PROBLEM_REPO=01-p-spin,04-mixed-spin-cauchy ./misc/scripts/generate_all.sh
#   PHASES=instances ./misc/scripts/generate_all.sh      # only phase 1
#   PHASES=models    ./misc/scripts/generate_all.sh      # only phase 2

set -euo pipefail
shopt -s nullglob

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

filter="${PROBLEM_REPO:-all}"
declare -A keep
if [[ "$filter" != "all" ]]; then
  IFS=',' read -ra entries <<<"$filter"
  for e in "${entries[@]}"; do keep["$e"]=1; done
fi

phases="${PHASES:-both}"

run_phase_1=0
run_phase_2=0
case "$phases" in
  both|all) run_phase_1=1; run_phase_2=1 ;;
  instances|inst|raw|1) run_phase_1=1 ;;
  models|model|hubo|2) run_phase_2=1 ;;
  *) echo "PHASES must be one of: both, instances, models" >&2; exit 1 ;;
esac

printf 'Filter = %s   Phases = %s\n' "$filter" "$phases"

# Repos kept on disk for reference but excluded from default sweeps.
EXCLUDED_REPO_SUFFIXES=("random-spin-glass")
is_excluded() {
  local name="$1" suf
  for suf in "${EXCLUDED_REPO_SUFFIXES[@]}"; do
    [[ "$name" == *"$suf" ]] && return 0
  done
  return 1
}

failures=()
for repo in "$ROOT_DIR"/[0-9][0-9]-*; do
  name="$(basename "$repo")"
  if [[ "$filter" != "all" && -z "${keep[$name]:-}" ]]; then
    continue
  fi
  if [[ "$filter" == "all" ]] && is_excluded "$name"; then
    continue
  fi

  if (( run_phase_1 )); then
    script="$repo/scripts/generate.sh"
    if [[ -x "$script" ]]; then
      printf '\n=== %s :: phase 1 (instances) ===\n' "$name"
      if ! "$script"; then
        failures+=("$name/instances")
        printf '!!! %s phase 1 failed\n' "$name"
      fi
    fi
  fi

  if (( run_phase_2 )); then
    for model_script in "$repo"/models/*/generate.sh; do
      enc="$(basename "$(dirname "$model_script")")"
      if [[ -x "$model_script" ]]; then
        printf '\n=== %s :: phase 2 (models/%s) ===\n' "$name" "$enc"
        if ! "$model_script"; then
          failures+=("$name/models/$enc")
          printf '!!! %s phase 2 (%s) failed\n' "$name" "$enc"
        fi
      fi
    done
  fi
done

if (( ${#failures[@]} > 0 )); then
  printf '\nFailed: %s\n' "${failures[*]}" >&2
  exit 1
fi
printf '\nAll requested phases generated.\n'
