#!/usr/bin/env bash
# The Rust back end: the commands of backends/BACKEND-TASK.md section 4. One JSON object on the last stdout line.
#   loop-run, gpu-run  : shell and the Rust binary only (no Python at run time). The build writes
#                        build/MODEL/PREC/run.env (the inputs folder, the tool chain line) beside the binary.
#   loop-build, gpu-build, gpu-check-cpu, gpu-routes : rb.py (Python: the generator gen.py at build time, the pilot's
#                        checkers and precision_check.py at check time).
# Tool chain: setup.sh (rustup into backends/rust/.toolchain: stable 1.97.0 for the host, nightly-2026-11-20 with
# nvptx64-nvidia-cuda for the kernel).
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# WSL2: the driver's libcuda lives in /usr/lib/wsl/lib
if [ -d /usr/lib/wsl/lib ]; then export LD_LIBRARY_PATH="/usr/lib/wsl/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"; fi
BUILD="${PILOT_BUILD_DIR:-$HERE/build}"

esc() { local s=${1//\\/\\\\}; s=${s//\"/\\\"}; s=${s//$'\n'/\\n}; s=${s//$'\t'/ }; printf '%s' "$s"; }
fail() { printf '{"platform": "rust", "command": "%s", "model": "%s", "ok": false, "error": "%s"}\n' "$1" "$2" "$(esc "$3")"; exit 0; }

# run.sh loop-run MODEL BOOK WORKERS PREC OUT  |  run.sh gpu-run MODEL BOOK PREC OUT
run_bin() {
  local cmd=$1 model=$2 prec=$3; shift 3
  local d="$BUILD/$model/$prec"
  [ -x "$d/rbk" ] && [ -f "$d/run.env" ] || fail "$cmd" "$model" "not built: run ./run.sh ${cmd%-run}-build $model $prec first"
  # shellcheck disable=SC1091
  . "$d/run.env"
  local args
  if [ "$cmd" = loop-run ]; then args=(loop "$1" "$2" "$3" "$RB_INPUTS")
  else
    [ -f "$d/kernel.ptx" ] || fail "$cmd" "$model" "not built: run ./run.sh gpu-build $model $prec first"
    args=(gpu "$1" "$2" "$RB_INPUTS" "$d/kernel.ptx")
  fi
  local errf out line
  errf=$(mktemp)
  out=$("$d/rbk" "${args[@]}" 2>"$errf")
  line=$(printf '%s\n' "$out" | grep '^{' | tail -n 1)
  if [ -z "$line" ]; then fail "$cmd" "$model" "no JSON from rbk: $(tail -c 2000 "$errf")"; fi
  if printf '%s' "$line" | grep -q '^{"error"'; then
    local e; e=$(printf '%s' "$line" | sed 's/^{"error": "\(.*\)"}$/\1/')
    fail "$cmd" "$model" "$e $(tail -c 1500 "$errf")"
  fi
  rm -f "$errf"
  printf '{"platform": "rust", "command": "%s", "model": "%s", "ok": true, "error": null, "toolchain": "%s", %s\n' \
    "$cmd" "$model" "$(esc "$RB_TOOLCHAIN")" "${line#\{}"
}

# run.sh data-prep MODEL OUT: the native data layer (Rust, task P2: prep/) from lifelib's model folder and its CSVs;
# every input field the schedule names. DV01: MYGA's data layer plus the shipped DV01 files it does not produce
# (esg_P and shock_key_months; no ESG generation). No Python.
data_prep() {
  local model=$1 out=$2
  [ -n "$model" ] && [ -n "$out" ] || fail data-prep "$model" "usage: run.sh data-prep MODEL OUT"
  local root="$HERE/../../../../.." prod
  case $model in
    myga|myga_*|dv01|dv01_*) prod=fixed_deferred_annuity/MYGA_US_SEC ;;
    ulsg|ulsg_*) prod=guaranteed_ul/ULSG_US_SEC ;;
    va|va_*) prod=variable_annuity/VA_US_SEC ;;
    *) fail data-prep "$model" "no data layer for $model" ;;
  esac
  local md="${PILOT_MODEL_DIR:-$root/lifelib/libraries/uslib/products/$prod}"
  local bin="$BUILD/target-prep/release/prep"
  if [ ! -x "$bin" ]; then
    local tc="$HERE/.toolchain"
    if [ -x "$tc/cargo/bin/cargo" ]; then export RUSTUP_HOME="$tc/rustup" CARGO_HOME="$tc/cargo" PATH="$tc/cargo/bin:$PATH"; fi
    (cd "$HERE/prep" && CARGO_TARGET_DIR="$BUILD/target-prep" cargo +1.97.0 build -q --release --locked) >&2 \
      || fail data-prep "$model" "building the data layer failed"
  fi
  local errf; errf=$(mktemp)
  local t0 t1
  t0=$(date +%s.%N)
  if [ "${model%%_*}" = dv01 ]; then "$bin" dv01 "$md" "$out" "$root/devnotes/platform-study/round2/pilot-inputs/dv01" 2>"$errf"
  else "$bin" "${model%%_*}" "$md" "$out" 2>"$errf"; fi || fail data-prep "$model" "$(tail -c 1500 "$errf")"
  t1=$(date +%s.%N)
  local msg; msg=$(tr '\n' ' ' < "$errf"); rm -f "$errf"
  printf '{"platform": "rust", "command": "data-prep", "model": "%s", "ok": true, "error": null, "out": "%s", "model_dir": "%s", "prepare_s": %s, "log": "%s"}\n' \
    "$model" "$(esc "$out")" "$(esc "$md")" "$(awk "BEGIN{printf \"%.4f\", $t1 - $t0}")" "$(esc "$msg")"
}

case "${1:-}" in
  data-prep) data_prep "${2:-}" "${3:-}" ;;
  loop-run) run_bin loop-run "$2" "$5" "$3" "$4" "$6" ;;
  gpu-run)  run_bin gpu-run "$2" "$4" "$3" "$5" ;;
  *) exec python3 "$HERE/rb.py" "$@" ;;
esac
