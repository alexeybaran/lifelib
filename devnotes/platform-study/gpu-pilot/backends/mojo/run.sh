#!/usr/bin/env bash
# The Mojo back end: the common commands of BACKEND-TASK section 4. One JSON object on the last line of stdout.
# Needs ./setup.sh first (Mojo 1.2.0, MAX 26.7.0 and numpy in .toolchain/venv).
#   data-prep runs the native data layer (Mojo, built by loop-build/gpu-build); run with no Python.
#   loop-run and gpu-run read the prepared data (PILOT_DATA, else build/data/MODEL, prepared on first use).
#   loop-run and gpu-run run no Python: this shell and the Mojo binaries only (the build wrote run.env and the
#   packed data next to each binary). The other commands (builds, gpu-check-cpu, gpu-routes) run adapter.py.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD="${PILOT_BUILD_DIR:-$HERE/build}"
REPS="${PILOT_REPS:-3}"
CMD="${1:-}"

jstr() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g' | tr '\n\t\r' '   '; }
fail() {  # fail MODEL MESSAGE
  printf '{"platform": "mojo", "command": "%s", "model": %s, "ok": false, "error": "%s"}\n' "$CMD" \
    "$( [ -n "$1" ] && printf '"%s"' "$1" || printf null)" "$(jstr "$2")"
  exit 0
}
[ -d /usr/lib/wsl/lib ] && export LD_LIBRARY_PATH="/usr/lib/wsl/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export MODULAR_TELEMETRY_ENABLED="${MODULAR_TELEMETRY_ENABLED:-false}"

data_prep() {  # data_prep MODEL OUT : the native data layer -> OUT/data/NAME.bin, OUT/data.kv (and data.json); sets PREP_S, NF
  local model=$1 out=$2 key=$1 log t0 t1 kind nm f
  local nested=no
  case "$model" in dv01*) key=myga; nested=yes;; *_*) key=${model%%_*};; esac
  [ -f "$BUILD/prep/$key/prep.env" ] || fail "$model" "data preparation not built: run.sh loop-build $model f64 builds it"
  # shellcheck disable=SC1090
  . "$BUILD/prep/$key/prep.env"
  mkdir -p "$out" || fail "$model" "cannot create $out"
  out="$(cd "$out" && pwd)"
  rm -rf "$out/data" "$out/data.kv" "$out/data.json" "$out/.layer"; mkdir -p "$out/data"
  log="$(mktemp)"
  t0=$(date +%s.%N)
  if [ "$nested" = no ]; then
    "$PREP_EXE" "$CSV_DIR" "$out" > "$log" 2>&1 || fail "$model" "data preparation failed: $(tail -c 1500 "$log")"
  else
    [ -f "$BUILD/prep/$model/sources.txt" ] || fail "$model" "field sources missing: run.sh loop-build $model f64"
    mkdir -p "$out/.layer/data"
    "$PREP_EXE" "$CSV_DIR" "$out/.layer" > "$log" 2>&1 || fail "$model" "data preparation failed: $(tail -c 1500 "$log")"
    : > "$out/data.kv"
    while read -r kind nm f; do
      if [ "$kind" = layer ]; then
        if [ -f "$out/.layer/data/$nm.bin" ]; then cp "$out/.layer/data/$nm.bin" "$out/data/"
        else grep "^data_$nm " "$out/.layer/data.kv" >> "$out/data.kv" || fail "$model" "no $nm in the data layer"; fi
      else
        cp "$f" "$out/data/$nm.bin" || fail "$model" "missing shipped file $f"
      fi
    done < "$BUILD/prep/$model/sources.txt"
    rm -rf "$out/.layer"
  fi
  t1=$(date +%s.%N)
  rm -f "$log"
  [ -f "$out/data.kv" ] || fail "$model" "data preparation wrote no data.kv"
  PREP_S=$(awk -v a="$t0" -v b="$t1" 'BEGIN { printf "%.6f", b - a }')
  NF=$(( $(ls "$out/data" | wc -l) + $(grep -c '^data_' "$out/data.kv") ))
  DOUT="$out"
}

run_bin() {  # run_bin KIND(loop|gpu) MODEL BOOK PREC OUT W ; sets FIELDS (the binary's JSON fields), N, OUTF
  local kind=$1 model=$2 book=$3 prec=$4 out=$5 w=$6 d exe rows mode log line
  d="$BUILD/$([ "$kind" = loop ] && echo cpu || echo gpu)/$model/$prec"
  exe="$d/$([ "$kind" = loop ] && echo loop || echo gpu)"
  [ -x "$exe" ] && [ -f "$d/run.env" ] || fail "$model" "not built: run.sh $kind-build $model $prec"
  # shellcheck disable=SC1091
  . "$d/run.env"
  mkdir -p "$out" || fail "$model" "cannot create $out"
  out="$(cd "$out" && pwd)"
  case "$book" in
    shipped) N=$POINTS ;;
    timing) [ "$KIND" = nested ] && fail "$model" "book 'timing': use twins1050"; N=$TIMING ;;
    twins1050) [ "$KIND" = nested ] || fail "$model" "book twins1050 is DV01's"; N=1050 ;;
    ''|*[!0-9]*) fail "$model" "unknown book $book" ;;
    *) N=$book ;;
  esac
  local dd="${PILOT_DATA:-$BUILD/data/$model}"
  if [ ! -f "$dd/data.kv" ]; then data_prep "$model" "$dd"; fi
  dd="$(cd "$dd" && pwd)"
  log="$(mktemp)"
  if [ "$KIND" = nested ]; then
    rows=$POINTS; [ "$book" = twins1050 ] && rows=7
    OUTF="$out"
    if [ "$kind" = loop ]; then
      "$exe" "$dd" "$N" "$rows" "$w" "$REPS" "$out" > "$log" 2>&1
    else
      "$exe" run "$dd" "$N" "$rows" "$REPS" "$out" > "$log" 2>&1
    fi
  else
    mode=totals; OUTF="$out/totals_$N.bin"
    [ "$book" = shipped ] && { mode=shipped; OUTF="$out/$SHIPPED_OUT"; }
    [ "$book" = timing ] && OUTF="$out/$TIMING_OUT"
    if [ "$kind" = loop ]; then
      "$exe" "$dd" "$N" "$w" "$REPS" "$mode" "$OUTF" "$out/discrete_shipped.bin" > "$log" 2>&1
    else
      "$exe" run "$dd" "$N" "$REPS" "$mode" "$OUTF" "$out/discrete_shipped.bin" > "$log" 2>&1
    fi
  fi
  local rc=$?
  line="$(grep '^RESULT {' "$log" | tail -1)"
  grep -v '^RESULT {' "$log" >&2
  if [ $rc -ne 0 ] || [ -z "$line" ]; then
    local msg; msg="$(tail -c 2000 "$log")"; rm -f "$log"
    fail "$model" "$(basename "$exe") failed (exit $rc): $msg"
  fi
  rm -f "$log"
  FIELDS="${line#RESULT \{}"; FIELDS="${FIELDS%\}}"
}

# One logical CPU per physical core (speed round, bulletin idea 9): the first logical CPU of each (package, core) from
# /sys topology, in CPU order. The loop drivers pin worker w to entry w when W <= the number of cores (else no
# pinning). PILOT_PIN=0 turns it off; a preset PILOT_CPUS is kept.
core_cpus() {
  for c in /sys/devices/system/cpu/cpu[0-9]*; do
    [ -r "$c/topology/core_id" ] || continue
    echo "${c##*cpu} $(cat "$c/topology/physical_package_id") $(cat "$c/topology/core_id")"
  done | sort -n | awk '!seen[$2" "$3]++ { printf "%s%s", (k++ ? "," : ""), $1 }'
}
if [ "${PILOT_PIN:-1}" != 0 ] && [ -z "${PILOT_CPUS:-}" ]; then
  PILOT_CPUS="$(core_cpus 2>/dev/null)"; export PILOT_CPUS
fi

case "$CMD" in
  data-prep)
    [ $# -eq 3 ] || fail "${2:-}" "usage: run.sh data-prep MODEL OUT"
    data_prep "$2" "$3"
    shipped=""
    [ -f "$BUILD/prep/$2/sources.txt" ] && shipped="$(awk '$1 == "shipped" { printf "%s\"%s\"", (n++ ? ", " : ""), $2 }' "$BUILD/prep/$2/sources.txt")"
    printf '{"platform": "mojo", "command": "data-prep", "model": "%s", "ok": true, "error": null, "out": "%s", "prepare_s": %s, "fields": %s, "shipped_fields": [%s], "note": "native (Mojo) data layer from the product CSVs; no Python"}\n' \
      "$2" "$DOUT" "$PREP_S" "$NF" "$shipped"
    ;;
  loop-run)
    [ $# -eq 6 ] || fail "${2:-}" "usage: run.sh loop-run MODEL BOOK WORKERS PREC OUT"
    run_bin loop "$2" "$3" "$5" "$6" "$4"
    printf '{"platform": "mojo", "command": "loop-run", "model": "%s", "ok": true, "error": null, "book": "%s", "policies": %s, "workers": %s, "precision": "%s", "out": "%s", "worker_kind": "%s", "toolchain": "%s", %s}\n' \
      "$2" "$3" "$N" "$4" "$5" "$OUTF" "$([ "$4" -gt 1 ] && echo 'forked processes' || echo 'none (W = 1)')" "$(jstr "$TOOLCHAIN")" "$FIELDS"
    ;;
  gpu-run)
    [ $# -eq 5 ] || fail "${2:-}" "usage: run.sh gpu-run MODEL BOOK PREC OUT"
    [ "${PILOT_GPU_ROUTE:-native}" = native ] || fail "$2" "the Mojo back end has one GPU route: native"
    run_bin gpu "$2" "$3" "$4" "$5" 1
    printf '{"platform": "mojo", "command": "gpu-run", "model": "%s", "ok": true, "error": null, "route": "native", "book": "%s", "policies": %s, "precision": "%s", "out": "%s", "toolchain": "%s; target nvidia:sm_86", %s}\n' \
      "$2" "$3" "$N" "$4" "$OUTF" "$(jstr "$TOOLCHAIN")" "$FIELDS"
    ;;
  *)
    PY="${PILOT_MOJO_VENV:-$HERE/.toolchain/venv}/bin/python"
    [ -x "$PY" ] || fail "" "toolchain missing: run backends/mojo/setup.sh"
    exec "$PY" "$HERE/adapter.py" "$@"
    ;;
esac
