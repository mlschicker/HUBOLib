# Shared helpers for per-family generate.sh scripts.
#
# Source this file with:
#   . "$ROOT_DIR/misc/scripts/_lib.sh"
#
# Each family owns a `scripts/` Cargo project that builds its raw-generator
# and HUBO-converter binaries. Bash drivers in `instances/` and
# `models/<enc>/` build then invoke those binaries.

# resolve_hues_root <arg-or-empty>
#   Echoes absolute HUES_ROOT path (defaults to <HUBOLib>/../hues).
resolve_hues_root() {
  local input="${1:-}"
  if [[ -z "$input" ]]; then
    input="$ROOT_DIR/../hues"
  fi
  if [[ ! -d "$input" ]]; then
    echo "error: hues root '$input' is not a directory" >&2
    return 1
  fi
  (cd "$input" && pwd)
}

# cargo_build_at <project_dir>
#   Runs `cargo build --release` inside the given Cargo project. Each
#   instance generator (scripts/) and per-encoding converter (models/<enc>/)
#   is its own one-binary project; the binary name equals the package name.
cargo_build_at() {
  local project_dir="$1"
  ( cd "$project_dir" && cargo build --release )
}

# run_if_missing <bin_path> <outfile> <args_before...> [-- <args_after...>]
#   Invokes BIN with `args_before OUTFILE args_after`.
#   Skips if OUTFILE already exists.
run_if_missing() {
  local bin="$1"
  local outfile="$2"
  shift 2

  local before=() after=()
  local seen_sep=0 arg
  for arg in "$@"; do
    if [[ "$arg" == "--" ]]; then
      seen_sep=1
      continue
    fi
    if (( seen_sep )); then after+=("$arg"); else before+=("$arg"); fi
  done

  if [[ -e "$outfile" ]]; then
    printf 'skip existing: %s\n' "$outfile"
    return 0
  fi

  "$bin" "${before[@]}" "$outfile" "${after[@]}"
}

# run_with_base <bin_path> <base> <check_path> <args_before...> [-- <args_after...>]
#   Like run_if_missing but BIN receives BASE; the skip-check is on CHECK_PATH
#   (used for generators that emit multiple sidecar files).
run_with_base() {
  local bin="$1"
  local base="$2"
  local check_path="$3"
  shift 3

  local before=() after=()
  local seen_sep=0 arg
  for arg in "$@"; do
    if [[ "$arg" == "--" ]]; then
      seen_sep=1
      continue
    fi
    if (( seen_sep )); then after+=("$arg"); else before+=("$arg"); fi
  done

  if [[ -e "$check_path" ]]; then
    printf 'skip existing: %s\n' "$check_path"
    return 0
  fi

  "$bin" "${before[@]}" "$base" "${after[@]}"
}

# convert_all <converter_bin> <raw_dir> <raw_ext> <out_dir>
#   For each <raw_dir>/*.<raw_ext>, invokes converter_bin to produce
#   <out_dir>/<stem>.hubo unless it already exists.
convert_all() {
  local bin="$1"
  local raw_dir="$2"
  local raw_ext="$3"
  local out_dir="$4"
  local generated=0 skipped=0 raw name out
  mkdir -p "$out_dir"
  shopt -s nullglob
  for raw in "$raw_dir"/*."$raw_ext"; do
    name="$(basename "$raw" ."$raw_ext")"
    out="$out_dir/${name}.hubo"
    if [[ -e "$out" ]]; then
      printf 'skip existing: %s\n' "$out"
      skipped=$((skipped + 1))
    else
      "$bin" "$raw" "$out"
      generated=$((generated + 1))
    fi
  done
  shopt -u nullglob
  printf '  generated=%d skipped=%d\n' "$generated" "$skipped"
}

pad() {
  printf "%0${1}d" "$2"
}
