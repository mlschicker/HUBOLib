#!/usr/bin/env bash
#
# Test hues's kernelization rules on representative HUBOLib instances.
#
# For each problem family, we pick the smallest (lexicographically-first)
# .hubo file under models/<encoding>/instances/ and invoke
# `hues --kernelization-scan` once per *cumulative* rule configuration:
#
#   1. none                    (no rules)
#   2. +dominance              (binary+spin dominance)
#   3. +roof_duality           (binary+spin QPBO/roof duality)
#   4. +coupling               (spin Thm-2.31 coupling reduction)
#   5. +sflip                  (S-flip symmetry breaking)
#
# All runs append to a single CSV (default: misc/metrics/kernelization_scan.csv)
# with a `config` column identifying which rule set was active.
#
# Permutation symmetry generators are detected with nauty on the colored
# incidence graph and are intrinsic to the instance, so they are computed
# exactly once per instance (on the "00_none" pass).  Each generator yields
# one symmetry-breaking cut downstream.
#
# Usage:
#   ./misc/scripts/run_kernelization_scan.sh                # all families, all instances
#   FAMILIES="01-p-spin,09-random-hubo" ./run_kernelization_scan.sh
#   INSTANCES_PER_FAMILY=3 ./run_kernelization_scan.sh      # first N per family
#
# Env vars:
#   HUES_BIN              path to hues release binary
#   SCIP_LIB_DIR           directory containing libscip.so.* (added to LD_LIBRARY_PATH)
#   FAMILIES               comma-separated list of family dirs (default: all NN-*)
#   INSTANCES_PER_FAMILY   number of instances to take per family (default: all)
#   OUT_CSV                output CSV path
#   KERN_MAX_ROUNDS        forwarded as --kern-max-rounds (default: 32)
#   CONFIGS                comma-separated subset of {none,dominance,roof_duality,coupling,sflip}
#                          (default: all five, applied cumulatively)
#   DETECT_PERM_SYM        1 to detect permutation symmetry generators on the
#                          "00_none" pass (default: 1)

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

HUES_BIN="${HUES_BIN:-/scratch/htc/mschicker/projects/hues/target/release/hues}"
SCIP_LIB_DIR="${SCIP_LIB_DIR:-/scratch/opt/mschicker/miniconda3/envs/ecole2/lib}"
FAMILIES="${FAMILIES:-}"
INSTANCES_PER_FAMILY="${INSTANCES_PER_FAMILY:-0}"   # 0 = all
OUT_CSV="${OUT_CSV:-$ROOT_DIR/misc/metrics/kernelization_scan.csv}"
KERN_MAX_ROUNDS="${KERN_MAX_ROUNDS:-32}"
CONFIGS="${CONFIGS:-none,dominance,roof_duality,coupling,sflip}"
DETECT_PERM_SYM="${DETECT_PERM_SYM:-1}"

if [[ ! -x "$HUES_BIN" ]]; then
  echo "hues binary not found or not executable: $HUES_BIN" >&2
  echo "build it via:  cargo build --release --bin hues" >&2
  exit 1
fi

if [[ -d "$SCIP_LIB_DIR" ]]; then
  export LD_LIBRARY_PATH="${SCIP_LIB_DIR}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi

# ---- Discover families --------------------------------------------------------
if [[ -z "$FAMILIES" ]]; then
  mapfile -t FAMILY_LIST < <(find "$ROOT_DIR" -maxdepth 1 -mindepth 1 -type d \
      -name '[0-9][0-9]-*' -printf '%f\n' | sort)
else
  IFS=',' read -ra FAMILY_LIST <<< "$FAMILIES"
fi

# ---- Pick representative instance(s) per family -------------------------------
declare -a INSTANCES
declare -a INSTANCE_LABELS
for fam in "${FAMILY_LIST[@]}"; do
  fam_dir="$ROOT_DIR/$fam"
  [[ -d "$fam_dir" ]] || { echo "skip: $fam (no such dir)" >&2; continue; }

  # Look under models/<encoding>/instances/ for .hubo files.
  mapfile -t found < <(find "$fam_dir/models" -path '*/instances/*.hubo' -type f 2>/dev/null | sort)
  if [[ ${#found[@]} -eq 0 ]]; then
    echo "skip: $fam (no .hubo files under models/*/instances/)" >&2
    continue
  fi

  take=$INSTANCES_PER_FAMILY
  if (( take == 0 )) || (( take > ${#found[@]} )); then take=${#found[@]}; fi
  for ((i = 0; i < take; i++)); do
    INSTANCES+=("${found[i]}")
    INSTANCE_LABELS+=("$fam")
  done
done

if [[ ${#INSTANCES[@]} -eq 0 ]]; then
  echo "no instances picked up; aborting" >&2
  exit 1
fi

echo "scan target: ${#INSTANCES[@]} instance(s) across ${#FAMILY_LIST[@]} family slot(s)"
# Per-family counts for a compact progress summary.
declare -A FAM_COUNT
for lbl in "${INSTANCE_LABELS[@]}"; do
  FAM_COUNT[$lbl]=$(( ${FAM_COUNT[$lbl]:-0} + 1 ))
done
for fam in "${FAMILY_LIST[@]}"; do
  if [[ -n "${FAM_COUNT[$fam]:-}" ]]; then
    echo "  $fam: ${FAM_COUNT[$fam]} instance(s)"
  fi
done

# ---- Build cumulative configs -------------------------------------------------
IFS=',' read -ra CONFIG_LIST <<< "$CONFIGS"

declare -a CONFIG_LABELS=()        # labels for the CSV "config" column
declare -a CONFIG_FLAGS=()         # space-separated --kern-enable-* flags
have_dom=0 have_rd=0 have_coup=0 have_sflip=0
acc_label=""

for cfg in "${CONFIG_LIST[@]}"; do
  case "$cfg" in
    none)
      acc_label="00_none"
      CONFIG_LABELS+=("$acc_label")
      CONFIG_FLAGS+=("")
      ;;
    dominance)
      have_dom=1
      acc_label="01_dominance"
      CONFIG_LABELS+=("$acc_label")
      CONFIG_FLAGS+=("--kern-enable-dominance")
      ;;
    roof_duality)
      have_rd=1
      flags="--kern-enable-roof-duality"
      (( have_dom )) && flags="--kern-enable-dominance $flags"
      acc_label="02_+roof_duality"
      CONFIG_LABELS+=("$acc_label")
      CONFIG_FLAGS+=("$flags")
      ;;
    coupling)
      have_coup=1
      flags="--kern-enable-coupling"
      (( have_dom )) && flags="--kern-enable-dominance $flags"
      (( have_rd  )) && flags="--kern-enable-roof-duality $flags"
      acc_label="03_+coupling"
      CONFIG_LABELS+=("$acc_label")
      CONFIG_FLAGS+=("$flags")
      ;;
    sflip)
      have_sflip=1
      flags="--kern-enable-sflip"
      (( have_dom  )) && flags="--kern-enable-dominance $flags"
      (( have_rd   )) && flags="--kern-enable-roof-duality $flags"
      (( have_coup )) && flags="--kern-enable-coupling $flags"
      acc_label="04_+sflip"
      CONFIG_LABELS+=("$acc_label")
      CONFIG_FLAGS+=("$flags")
      ;;
    *)
      echo "unknown config: $cfg (expected: none, dominance, roof_duality, coupling, sflip)" >&2
      exit 1
      ;;
  esac
done

# ---- Run the scan -------------------------------------------------------------
mkdir -p "$(dirname "$OUT_CSV")"
# Wipe CSV so re-runs start clean (the hues binary handles header on first append).
rm -f "$OUT_CSV"

echo
echo "writing CSV to: $OUT_CSV"
echo "configs:        ${CONFIG_LABELS[*]}"
echo "max_rounds:     $KERN_MAX_ROUNDS"
echo

for cfg_i in "${!CONFIG_LABELS[@]}"; do
  label="${CONFIG_LABELS[cfg_i]}"
  flags="${CONFIG_FLAGS[cfg_i]}"

  # Run permutation-symmetry detection exactly once per instance (on the first
  # config pass).  Symmetries are intrinsic and don't depend on which rules
  # are enabled, and nauty can be the slowest part of the scan on
  # symmetric instances.
  perm_flag=""
  if (( cfg_i == 0 )) && (( DETECT_PERM_SYM == 1 )); then
    perm_flag="--kern-detect-perm-symmetries"
  fi

  echo "─── config: $label ${flags:-(no rules)} ${perm_flag} ───"
  done_count=0
  total=${#INSTANCES[@]}
  for inst in "${INSTANCES[@]}"; do
    # Costas arrays grow super-polynomially; nauty on costas_n>=7 is too slow
    # to be useful for a scan, so skip permutation-symmetry detection there.
    inst_perm_flag="$perm_flag"
    if [[ -n "$inst_perm_flag" && "$inst" == *06-costas-arrays/* ]]; then
      if [[ "$inst" =~ costas_n0([7-9])\.hubo$ ]] || [[ "$inst" =~ costas_n1[0-9]\.hubo$ ]]; then
        inst_perm_flag=""
      fi
    fi

    # shellcheck disable=SC2086
    "$HUES_BIN" \
      --kernelization-scan \
      --kernelization-scan-csv "$OUT_CSV" \
      --kern-config-label "$label" \
      --kern-max-rounds "$KERN_MAX_ROUNDS" \
      $flags \
      $inst_perm_flag \
      -v warn \
      "$inst" >/dev/null 2>&1 || {
        echo "  ! hues failed on $inst (config=$label)"
        continue
      }
    done_count=$((done_count + 1))
    if (( done_count % 25 == 0 )) || (( done_count == total )); then
      printf "  ... %d / %d\n" "$done_count" "$total"
    fi
  done
done

echo
echo "done. summary (sum across instances, per config):"
printf "  %-22s %6s %12s %14s\n" "config" "n" "vars_fixed" "terms_elim"
awk -F, 'NR>1 { n[$1]++; vf[$1]+=$8; te[$1]+=$9 } END {
  for (c in n) printf "  %-22s %6d %12d %14d\n", c, n[c], vf[c], te[c];
}' "$OUT_CSV" | sort
echo
echo "full CSV: $OUT_CSV"
