#!/usr/bin/env bash
# Codon back end: the common commands of backends/BACKEND-TASK.md section 4 (one JSON object on the last stdout line).
#   ./run.sh loop-build MODEL PREC | loop-run MODEL BOOK WORKERS PREC OUT | gpu-build MODEL PREC
#   ./run.sh gpu-run MODEL BOOK PREC OUT | gpu-check-cpu MODEL PREC | gpu-routes | data-prep MODEL OUT
# data-prep: the native data layer (Codon, data/: the task P2 recipes) reads the model's folder and CSVs
# (pilot-package/models/<product>/<MODEL>/) and writes every input field the schedule names into OUT; loop-run,
# gpu-run and gpu-check-cpu then read OUT instead of the old prepared folders (recorded in build/inputs_MODEL.env).
# No CPython anywhere in generate, build or run: this script (bash), the Codon generator (gen.codon, built once into
# build/gen/gen), the Codon compiler, g++ (the CPU check of the kernel source) and the Codon-compiled programs.
# The only Python is the evaluator's own tools that gpu-check-cpu calls from outside: the pilot's checkers and
# precision/precision_check.py (PILOT_CHECK_PYTHON, else backends/.venv/bin/python, else python3).
# Needs setup.sh first.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKENDS="$(dirname "$HERE")"
BUILD="${PILOT_BUILD_DIR:-$HERE/build}"
REPS="${PILOT_REPS:-3}"
TC="$HERE/.toolchain"
CODON="${PILOT_CODON:-$TC/codon-0.20.8-linux-x86_64/bin/codon}"
NVRTC="${PILOT_NVRTC:-$TC/nvrtc/nvidia/cu13/lib/libnvrtc.so.13}"
CMD="${1:-}"
# switches (coordinator, items 5a and 5b; the new behaviour is the default):
#   PILOT_F32_REDUCE=1|0  f32 build: binary32 per-thread values, warp tree and warp-order adds (1) or binary64 (0)
#   PILOT_ROUND_F64=0|1   round(x, n) and round(x) in the build's precision (0) or in binary64 (1), at generation
F32_REDUCE="${PILOT_F32_REDUCE:-1}"
export PILOT_ROUND_F64="${PILOT_ROUND_F64:-0}"
GXX_FLAGS=(-O2 -std=c++17 -ffp-contract=off -fno-fast-math -shared -fPIC)
# CPU loop form (owner's R1, best settings): -release (LLVM O3), host-native target (default), FMA contraction on.
# --fp-contract=fast lets the LLVM back end fuse a*b+c; it sets no reassoc/nnan/ninf/nsz/afn flags (no fast-math).
LOOP_CODON_FLAGS=(-release --fp-contract=fast)
TOOLCHAIN='{"codon": "0.20.8 (LLVM 20.1.7, X86 target only; relocatable build from the toolkit repository)", "generator": "gen.codon (Codon-compiled)", "nvrtc": "13.0.88 (nvidia-cuda-nvrtc wheel, unpacked by setup.sh)", "flags": {"codon_loop": "build -release --fp-contract=fast (host-native target; FMA contraction on; no fast-math flags; owner R1)", "codon_hosts_and_tools": "build -release", "nvrtc": "--gpu-architecture=compute_86 -default-device --std=c++17 (--fmad default true: FMA contraction on, R2; no --use_fast_math)", "gxx_shim": "-O2 -std=c++17 -ffp-contract=off -fno-fast-math"}, "python": "none in generate, build or run; the evaluator checkers only in gpu-check-cpu"}'

# ---------------------------------------------------------------------------------------------------- helpers
jesc() {   # a JSON string body: ANSI colours removed, backslashes and quotes escaped, control characters as spaces
  printf '%s' "$1" | sed -e 's/\x1b\[[0-9;]*m//g' -e 's/\\/\\\\/g' -e 's/"/\\"/g' | tr '\n\t\r' '   ' | tr -d '\000' | cut -c1-4000
}
jstr() { printf '"%s"' "$(jesc "$1")"; }
now() { date +%s.%N; }
since() { awk -v a="$1" -v b="$(now)" 'BEGIN { printf "%.6f", b - a }'; }

fail() {   # MODEL, message: ok false
  printf '{"platform": "codon", "command": "%s", "model": %s, "ok": false, "error": "%s", "toolchain": %s}\n' \
    "$CMD" "$([ -n "$1" ] && printf '"%s"' "$1" || printf null)" "$(jesc "$2")" "$TOOLCHAIN"
  exit 1
}

ok_json() {   # MODEL, the command's own keys (a JSON fragment)
  printf '{"platform": "codon", "command": "%s", "model": %s, "ok": true, "error": null, %s, "toolchain": %s}\n' \
    "$CMD" "$([ -n "$1" ] && printf '"%s"' "$1" || printf null)" "$2" "$TOOLCHAIN"
}

LOG=""
step() {   # run a build step; its output to $LOG; on failure, ok false with the log's tail
  if ! "$@" >>"$LOG" 2>&1; then
    fail "$MODEL" "$(basename "$1") failed: $(tail -c 3000 "$LOG")"
  fi
}

check_book() {
  case "$1" in
    shipped|timing|twins1050) return 0 ;;
    *) [[ "$1" =~ ^[0-9]+$ ]] && [ "$1" -gt 0 ] ;;
  esac
}
check_prec() { case "$1" in f64|f32|mixed) return 0 ;; *) return 1 ;; esac; }

codon_tool() {   # build a Codon tool once (or when its source is newer): NAME SOURCE...
  local name="$1"; shift
  local d="$BUILD/tools"; mkdir -p "$d"
  local exe="$d/$name" newer=0 f
  for f in "$@"; do [ "$f" -nt "$exe" ] && newer=1; done
  if [ ! -x "$exe" ] || [ $newer = 1 ]; then
    for f in "$@"; do cp "$f" "$d/"; done
    [ -x "$CODON" ] || fail "${MODEL:-}" "Codon not found at $CODON: run setup.sh (or set PILOT_CODON)"
    local t0; t0=$(now)
    "$CODON" build -release -exe -o "$exe" "$d/$(basename "$1")" >"$d/$name.log" 2>&1 \
      || fail "${MODEL:-}" "building the $name tool failed: $(tail -c 2000 "$d/$name.log")"
    since "$t0" > "$d/$name.build_s"
  fi
}

GEN="$BUILD/tools/gen"
gen_tool() { codon_tool gen "$HERE/gen.codon"; }

load_schedule() {   # MODEL: the schedule's facts (S_INPUTS, S_NESTED, S_CHECK, ...) from the Codon generator
  SCHED="$BACKENDS/schedule/$1.json"
  [ -f "$SCHED" ] || fail "$1" "no schedule $SCHED"
  gen_tool
  local info; info="$("$GEN" "$SCHED" info 2>&1)" || fail "$1" "reading the schedule failed: $info"
  eval "$info"
  [ -d "$S_INPUTS/data" ] || fail "$1" "inputs missing: $S_INPUTS (DV01: the pilot's models/dv01/make_inputs.py prepares them)"
}

MODELS="${PILOT_MODELS_DIR:-$( [ -f "$TC/models.path" ] && cat "$TC/models.path" || echo "$TC/toolkit/pilot-package/models")}"

resolve_inputs() {   # MODEL: INPUTS = the data-prep output if one was made (or PILOT_INPUTS), else keep the given one
  if [ -n "${PILOT_INPUTS:-}" ]; then INPUTS="$PILOT_INPUTS"
  elif [ -f "$BUILD/inputs_$1.env" ]; then . "$BUILD/inputs_$1.env"; fi
}

data_prep() {   # MODEL OUT: the native data layer
  local recipe mdir
  case "$MODEL" in
    myga|dv01|dv01_25bp) recipe=myga_data; mdir="fixed_deferred_annuity/MYGA_US_SEC" ;;
    ulsg) recipe=ulsg_data; mdir="guaranteed_ul/ULSG_US_SEC" ;;
    va) recipe=va_data; mdir="variable_annuity/VA_US_SEC" ;;
    *) fail "$MODEL" "no native data layer for model $MODEL" ;;
  esac
  [ -d "$MODELS/$mdir" ] || fail "$MODEL" "model folder not found: $MODELS/$mdir (set PILOT_MODELS_DIR to the toolkit's pilot-package/models)"
  codon_tool "$recipe" "$HERE/data/$recipe.codon" "$HERE/data/csvlib.codon" "$HERE/data/pio.codon"
  rm -rf "$OUT"; mkdir -p "$OUT" || fail "$MODEL" "cannot create $OUT"
  OUT="$(cd "$OUT" && pwd)"
  local t0; t0=$(now)
  "$BUILD/tools/$recipe" "$MODELS/$mdir" "$OUT" >"$BUILD/tools/$recipe.run.log" 2>&1 \
    || fail "$MODEL" "data layer failed: $(tail -c 2000 "$BUILD/tools/$recipe.run.log")"
  PREP_S=$(since "$t0")
  SHIPPED_JSON="[]"
  if [ "$S_NESTED" = 1 ]; then
    # DV01: the per-policy and table fields equal to MYGA's come from the data layer; what it does not produce
    # (the ESG price table, the shock key months) is copied from the shipped inputs. The item parameters and the
    # imports are set at run time.
    local f list=""
    for f in esg_P shock_key_months; do
      cp "$S_INPUTS/data/$f.bin" "$OUT/data/$f.bin" || fail "$MODEL" "shipped field $f missing in $S_INPUTS"
      list="$list${list:+, }\"$f\""
    done
    SHIPPED_JSON="[$list]"
  fi
  printf "INPUTS='%s'\n" "$OUT" > "$BUILD/inputs_$MODEL.env"
  NFILES=$(ls "$OUT/data" | wc -l)
}

write_env() {   # DIR [NVRTC_S]: the run-time facts for loop-run / gpu-run
  { printf "INPUTS='%s'\nNESTED=%s\n" "$S_INPUTS" "$S_NESTED"; [ $# -gt 1 ] && printf "NVRTC_S=%s\n" "$2"; } > "$1/run.env"
}

run_bin() {   # MODEL, leading keys, command...: on success the wrapped JSON, else ok false with its stderr
  local model="$1" head="$2"; shift 2
  local err out rc
  err="$(mktemp)"
  out="$("$@" 2>"$err")"; rc=$?
  if [ $rc -ne 0 ]; then
    local msg; msg="$(tail -c 3000 "$err")"; rm -f "$err"
    fail "$model" "$(basename "$1") exited $rc: $msg"
  fi
  cat "$err" >&2; rm -f "$err"
  local j; j="$(printf '%s\n' "$out" | grep '^{' | tail -1)"
  [ -n "$j" ] || fail "$model" "no JSON from $(basename "$1")"
  printf '{"platform": "codon", "command": "%s", "model": "%s", "ok": true, "error": null, %s, "toolchain": %s, %s\n' \
    "$CMD" "$model" "$head" "$TOOLCHAIN" "${j#\{}"
}

ptx_f64_json() {   # PTX: float64 instructions (any opcode with a .f64 type) per kernel, inside the month loop (between
  # the PILOT_MONTH_LOOP markers) and outside, and in the device functions the kernels call. Static counts.
  awk '
    /^\.visible \.entry/ { s = $0; sub(/^.*\.entry[ \t]+/, "", s); sub(/\(.*$/, "", s); cur = s; kind = "k"; order[++n] = s; inl = 0; next }
    /^\.(visible |extern |weak )*\.func/ { s = $0; sub(/^.*\.func[ \t]+(\([^)]*\)[ \t]*)?/, "", s); sub(/\(.*$/, "", s); cur = s; kind = "f"; next }
    /PILOT_MONTH_LOOP_BEGIN/ { inl = 1; next }
    /PILOT_MONTH_LOOP_END/ { inl = 0; next }
    /\.f64/ && $0 !~ /^[ \t]*(\/\/|\.reg|\.param|\.local|\.shared|\.global|\.const)/ {
        if (kind == "k") { if (inl) li[cur]++; else lo[cur]++ } else if (kind == "f") fx[cur]++ }
    END { printf "{"; for (k = 1; k <= n; k++) { f = order[k]
            printf "%s\"%s\": {\"in_month_loop\": %d, \"outside\": %d}", (k > 1 ? ", " : ""), f, li[f] + 0, lo[f] + 0 }
          printf ", \"called_functions\": {"; c = 0
          for (f in fx) { printf "%s\"%s\": %d", (c++ ? ", " : ""), f, fx[f] }
          printf "}}" }' "$1"
}

ptxas_json() {   # the ptxas -v log: {kernel: {registers, stack_bytes, spill_stores_bytes, spill_loads_bytes, cmem0_bytes}}
  awk '
    /Compiling entry function/ { s = $0; sub(/^[^'\'']*'\''/, "", s); sub(/'\''.*$/, "", s); fn = s; order[++n] = fn }
    /Function properties for/ { cur = $NF }      # an entry, or a device function it calls (not counted)
    { for (i = 1; i < NF; i++) {
        if (cur == fn && $(i+1) == "bytes" && $(i+2) == "stack") st[fn] = $i
        if (cur == fn && $(i+1) == "bytes" && $(i+2) == "spill" && $(i+3) ~ /^stores/) ss[fn] = $i
        if (cur == fn && $(i+1) == "bytes" && $(i+2) == "spill" && $(i+3) ~ /^loads/) sl[fn] = $i
        if ($i == "Used" && $(i+2) ~ /^registers/) rg[fn] = $(i+1)
        if ($(i+1) == "bytes" && $(i+2) ~ /^cmem\[0\]/) cm[fn] = $i } }
    END { printf "{"; for (k = 1; k <= n; k++) { f = order[k]
            printf "%s\"%s\": {\"registers\": %s, \"stack_bytes\": %s, \"spill_stores_bytes\": %s, \"spill_loads_bytes\": %s, \"cmem0_bytes\": %s}",
              (k > 1 ? ", " : ""), f, (rg[f] == "" ? "null" : rg[f]), (st[f] == "" ? "null" : st[f]),
              (ss[f] == "" ? "null" : ss[f]), (sl[f] == "" ? "null" : sl[f]), (cm[f] == "" ? "null" : cm[f]) }
          printf "}" }' "$1"
}

# ---------------------------------------------------------------------------------------------------- builds
build_stamp() {   # loop|gpu: a hash of every input of that build (schedule, generator, runtime, drivers, kernels, run.sh,
  # switches); a build records it in DIR/stamp and gpu-check-cpu, loop-run and gpu-run compare against it, so a build
  # left from older sources is never reused (it was: a stale pre-stable-forms ULSG f32 GPU build in a later gate)
  { printf '%s\n' "$1" "$MODEL" "$PREC" "$F32_REDUCE" "${PILOT_ROUND_F64:-0}" "${PILOT_INLINE_KEYED:-1}"
    cat "$BACKENDS/schedule/$MODEL.json" "$HERE/gen.codon" "$HERE/rt.codon" "$HERE/run.sh"
    if [ "$1" = loop ]; then cat "$HERE/loop.codon" "$HERE/loop_dv01.codon"
    else cat "$HERE/gpu.codon" "$HERE/gpu_dv01.codon" "$HERE"/gpu/*; fi
  } | sha256sum | cut -c1-16
}
stamp_ok() {   # loop|gpu DIR
  [ -f "$2/stamp" ] && [ "$(cat "$2/stamp")" = "$(build_stamp "$1")" ]
}

loop_build() {
  local d="$BUILD/loop_${MODEL}_${PREC}"
  mkdir -p "$d"; LOG="$d/build.log"; : > "$LOG"
  local t0; t0=$(now)
  if [ "$S_NESTED" = 1 ]; then
    step "$GEN" "$SCHED" "$PREC" codon "$d"
    cp "$HERE/loop_dv01.codon" "$d/loop_main.codon"
  else
    step "$GEN" "$SCHED" "$PREC" codon "$d/genmod.codon"
    sed 's/^from GENMOD import \*/from genmod import */' "$HERE/loop.codon" > "$d/loop_main.codon"
  fi
  cp "$HERE/rt.codon" "$d/"
  GEN_S=$(since "$t0")
  t0=$(now)
  # speed round: a model with an item level (DV01) inlines deeper: its item month code calls chains of keyed functions
  local xf=(); [ "$S_NESTED" = 1 ] && xf=(--inline-threshold=1000)
  step "$CODON" build "${LOOP_CODON_FLAGS[@]}" "${xf[@]}" -exe -o "$d/loop" "$d/loop_main.codon"
  BUILD_S=$(since "$t0")
  write_env "$d"
  build_stamp loop > "$d/stamp"
}

gpu_build() {
  local d="$BUILD/gpu_${MODEL}_${PREC}"
  mkdir -p "$d"; LOG="$d/build.log"; : > "$LOG"
  local t0; t0=$(now)
  local kern="$HERE/gpu/kernel.cuh" shim="$HERE/gpu/shim.cpp" main="gpu_main.codon"
  if [ "$S_NESTED" = 1 ]; then
    step "$GEN" "$SCHED" "$PREC" cuda "$d"
    step "$GEN" "$SCHED" "$PREC" gpuhost "$d"
    kern="$HERE/gpu/kernel_dv01.cuh"; shim="$HERE/gpu/shim_dv01.cpp"; main="gpu_dv01.codon"
    cp "$HERE/gpu_dv01.codon" "$d/"
  else
    step "$GEN" "$SCHED" "$PREC" cuda "$d/model.cuh"
    step "$GEN" "$SCHED" "$PREC" gpuhost "$d/gen_host.codon"
  fi
  # one source for NVRTC (no include paths needed): the switches, py.cuh + codon_rt.cuh + model.cuh + the driver
  { printf '#define PILOT_F32_REDUCE %s\n' "$F32_REDUCE"
    for f in "$HERE/gpu/py.cuh" "$HERE/gpu/codon_rt.cuh" "$d/model.cuh" "$kern"; do
      printf '// ---- %s\n' "$(basename "$f")"; cat "$f"; printf '\n'; done; } > "$d/kernel.cu"
  GEN_S=$(since "$t0")
  t0=$(now)
  cp "$HERE/rt.codon" "$d/"
  sed 's/^from GENHOST import \*/from gen_host import */' "$HERE/gpu.codon" > "$d/gpu_main.codon"
  step "$CODON" build -release -exe -o "$d/gpuhost" "$d/$main"
  step g++ "${GXX_FLAGS[@]}" -DPILOT_F32_REDUCE="$F32_REDUCE" -I"$HERE/gpu" -I"$d" "$shim" -o "$d/shim.so"
  [ -f "$NVRTC" ] || fail "$MODEL" "NVRTC not found at $NVRTC: run setup.sh (or set PILOT_NVRTC)"
  local nv
  nv="$(LD_LIBRARY_PATH="$(dirname "$NVRTC")${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
        "$d/gpuhost" compile "$d/kernel.cu" "$d" "$NVRTC" 2>>"$LOG")" \
    || fail "$MODEL" "NVRTC compile failed: $(tail -c 3000 "$LOG")"
  nv="$(printf '%s\n' "$nv" | grep '^{' | tail -1)"
  NVRTC_JSON="${nv%\}}, \"ptxas\": $(ptxas_json "$d/nvrtc_log_sm_86.txt"), \"ptx_f64_instructions\": $(ptx_f64_json "$d/kernel.ptx")}"
  printf '%s\n' "$NVRTC_JSON" > "$d/nvrtc.json"
  BUILD_S=$(since "$t0")
  local nvs; nvs="$(printf '%s' "$nv" | sed -n 's/.*"ptx_compile_s": \([0-9.e+-]*\).*/\1/p')"
  write_env "$d" "${nvs:-null}"
  build_stamp gpu > "$d/stamp"
}

# ---------------------------------------------------------------------------------------------------- checks
CHECKS=()
add_check() {   # ok (true|false|null), what, detail (a JSON value)
  CHECKS+=("{\"what\": $(jstr "$2"), \"ok\": $1, \"detail\": $3}")
}
CPY=""
check_python() {
  if [ -n "${PILOT_CHECK_PYTHON:-}" ]; then CPY="$PILOT_CHECK_PYTHON"
  elif [ -x "$BACKENDS/.venv/bin/python" ]; then CPY="$BACKENDS/.venv/bin/python"
  else CPY="$(command -v python3 || true)"; fi
}
checker() {   # BOOK OUT: the pilot's checker; sets CK_RC and CK_OUT (its last lines)
  if [ -z "$CPY" ]; then CK_RC=99; CK_OUT="no Python for the evaluator's checker"; return; fi
  local o; o="$("$CPY" "$S_CHECK" "$1" "$2" "$S_CHECK_INPUTS" 2>&1)"; CK_RC=$?
  CK_OUT="$(printf '%s\n' "$o" | grep -v '^\s*$' | tail -4 | tr '\n' '|' | sed 's/|$//; s/|/ | /g')"
}
precision_test() {   # REF CAND: sets PT_RC and PT_OUT
  if [ -z "$CPY" ]; then PT_RC=99; PT_OUT="no Python for the evaluator's precision test"; return; fi
  PT_OUT="$("$CPY" "$BACKENDS/precision/precision_check.py" "$MODEL" "$1" "$2" 2>&1)"; PT_RC=$?
}
hostrun() {   # DEVICE IMAGE BOOK OUT [env...]: the GPU host; prints its JSON line
  local dev="$1" img="$2" book="$3" out="$4" d="$BUILD/gpu_${MODEL}_${PREC}"
  mkdir -p "$out"
  local INPUTS="$S_INPUTS"; resolve_inputs "$MODEL"
  "$d/gpuhost" "$dev" "$img" "$INPUTS" "$book" "$out" "$REPS" 2>>"$BUILD/check/${MODEL}_${PREC}.log" | grep '^{' | tail -1
}
okflag() {   # strict (1|0), rc: true / false / null (information)
  if [ "$1" = 1 ]; then [ "$2" = 0 ] && echo true || echo false
  else [ "$2" = 0 ] && echo true || echo null; fi
}

gpu_check() {
  local d="$BUILD/gpu_${MODEL}_${PREC}" base="$BUILD/check/${MODEL}_${PREC}" strict=0 j
  [ "$PREC" = f64 ] && strict=1
  [ -x "$d/gpuhost" ] && [ -f "$d/nvrtc.json" ] && stamp_ok gpu "$d" || gpu_build    # rebuilt when stale
  mkdir -p "$base"; : > "$BUILD/check/${MODEL}_${PREC}.log"
  check_python
  add_check true "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (NVRTC defaults: FMA contraction on, no fast-math), ptxas -v; the PTX is kept as kernel.ptx in this check's folder" "$(cat "$d/nvrtc.json")"
  cp "$d/kernel.ptx" "$base/kernel.ptx"
  rm -f "$base/stamp"        # set again once this build's runs are in (the f64 outputs are a later f32 check's reference)
  local books=(shipped timing) outs=()
  [ "$S_NESTED" = 1 ] && books=(shipped twins1050)
  for book in "${books[@]}"; do
    local out="$base/$book"
    j="$(hostrun cpu "$d/shim.so" "$book" "$out")"
    if [ -z "$j" ]; then add_check false "kernel source on the CPU (shim), $book: run" "$(jstr "$(tail -c 2000 "$BUILD/check/${MODEL}_${PREC}.log")")"; continue; fi
    local errfree=false; printf '%s' "$j" | grep -q '"errors": {"policies": 0,' && errfree=true
    add_check "$errfree" "kernel source on the CPU (shim: blocks of 128, warp tree, warps and blocks in order; the same Codon host), $book: run" "$j"
    checker "$book" "$out"
    add_check "$(okflag $strict $CK_RC)" "$(basename "$S_CHECK") $book on the CPU-run kernel$([ $strict = 1 ] || echo " (float64 tolerance; information for $PREC)")" "$(jstr "$CK_OUT")"
    if [ "$S_NESTED" = 1 ]; then   # the device-reduction dv01/cs01, as information
      mkdir -p "${out}_devicesums"
      cp "$out/liability_pv.bin" "${out}_devicesums/"; cp "$out/dv01_device.bin" "${out}_devicesums/dv01.bin"; cp "$out/cs01_device.bin" "${out}_devicesums/cs01.bin"
      checker "$book" "${out}_devicesums"
      add_check "$( [ $CK_RC = 0 ] && echo true || echo null)" "$(basename "$S_CHECK") $book, dv01/cs01 from the device reductions (information; judged by the precision test)" "$(jstr "$CK_OUT")"
    fi
  done
  [ "$PREC" = f64 ] && cp "$d/stamp" "$base/stamp"     # these outputs are the reference of a later f32/mixed check
  if [ "$S_NESTED" = 0 ]; then
    codon_tool cmpbin "$HERE/tools/cmpbin.codon" "$HERE/rt.codon"
    add_check null "shipped book per policy against the inputs' float64 references" \
      "$("$BUILD/tools/cmpbin" "$base/shipped/$S_SHIPPED_OUT" "$S_INPUTS/results_shipped.bin" "$S_NQ" "$S_T" "$S_QNAMES")"
  fi
  # precision test: this PREC's CPU-run kernel against the f64 CPU-run kernel (and the device sums for DV01)
  if [ "$PREC" != f64 ] || [ "$S_NESTED" = 1 ]; then
    local refbase="$BUILD/check/${MODEL}_f64"
    if [ "$PREC" != f64 ]; then
      # the f64 reference: a current f64 build (rebuilt when stale) and outputs made by that build (its stamp)
      local keep="$PREC" d64="$BUILD/gpu_${MODEL}_f64"; PREC=f64
      { [ -x "$d64/gpuhost" ] && stamp_ok gpu "$d64"; } || gpu_build
      if [ "$(cat "$refbase/stamp" 2>/dev/null)" != "$(cat "$d64/stamp")" ] \
         || [ ! -f "$refbase/${books[0]}/$S_SHIPPED_OUT" ] || [ ! -f "$refbase/${books[1]}/$S_SHIPPED_OUT" ]; then
        rm -rf "$refbase"; mkdir -p "$refbase"
        for book in "${books[@]}"; do hostrun cpu "$d64/shim.so" "$book" "$refbase/$book" >/dev/null; done
        cp "$d64/stamp" "$refbase/stamp"
      fi
      PREC="$keep"
    fi
    if [ "$S_NESTED" = 0 ]; then   # one folder with both books' files, as precision_check expects
      mkdir -p "$refbase/both" "$base/both"
      cp "$refbase/shipped/"* "$refbase/timing/"* "$refbase/both/" 2>/dev/null
      cp "$base/shipped/"* "$base/timing/"* "$base/both/" 2>/dev/null
      precision_test "$refbase/both" "$base/both"
      add_check "$([ $PT_RC = 0 ] && echo true || echo false)" "precision test: CPU-run kernel $PREC against CPU-run kernel f64" "$(jstr "$PT_OUT")"
    else
      for book in "${books[@]}"; do
        if [ "$PREC" != f64 ]; then
          precision_test "$refbase/$book" "$base/$book"
          add_check "$([ $PT_RC = 0 ] && echo true || echo false)" "precision test, $book: CPU-run kernel $PREC against CPU-run kernel f64" "$(jstr "$PT_OUT")"
        fi
        precision_test "$refbase/$book" "$base/${book}_devicesums"
        add_check "$([ $PT_RC = 0 ] && echo true || echo false)" "precision test, $book: the device-reduction dv01/cs01 ($PREC) against the CPU-run kernel f64 (index-order sums)" "$(jstr "$PT_OUT")"
      done
    fi
  fi
  # gpu-run's CUDA host path against the mock libcuda.so.1 (a CPU stand-in that runs the launches on the shim)
  local mk="$BUILD/mockcuda" mout="$base/shipped_mockcuda"
  mkdir -p "$mk"
  if g++ -O2 -std=c++17 -shared -fPIC "$HERE/gpu/mock_libcuda.cpp" -o "$mk/libcuda.so.1" -ldl >>"$BUILD/check/${MODEL}_${PREC}.log" 2>&1; then
    j="$(LD_LIBRARY_PATH="$mk${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" MOCK_SHIM="$d/shim.so" hostrun cuda "$d/kernel.ptx" shipped "$mout")"
    local same=true f
    for f in "$base/shipped/"*.bin; do cmp -s "$f" "$mout/$(basename "$f")" || same=false; done
    if [ -z "$j" ]; then add_check false "gpu-run's CUDA host path against a mock libcuda.so.1" "$(jstr "$(tail -c 2000 "$BUILD/check/${MODEL}_${PREC}.log")")"
    else
      checker shipped "$mout"
      # owner ruling (66aa99f7): correctness by tolerance; bit-equality with the shim run is information only.
      # f64: the checker; f32/mixed: an error-free run (its precision is judged on the shim run above)
      local ok=true
      if [ $strict = 1 ]; then [ $CK_RC = 0 ] || ok=false
      else printf '%s' "$j" | grep -q '"errors": {"policies": 0,' || ok=false; fi
      add_check "$ok" "gpu-run's CUDA host path (driver API, PTX load, chunked launches) against a mock libcuda.so.1 on the CPU: $([ $strict = 1 ] && echo "checker" || echo "error-free run") (bit-equality with the shim run as information)" \
        "{\"run\": $j, \"bit_equal_to_shim_run\": $same, \"checker\": $(jstr "$CK_OUT")}"
    fi
  else
    add_check false "building the mock libcuda.so.1" "$(jstr "$(tail -c 2000 "$BUILD/check/${MODEL}_${PREC}.log")")"
  fi
  local IFS=,
  CHECKS_JSON="[${CHECKS[*]}]"
}

# ---------------------------------------------------------------------------------------------------- commands
case "$CMD" in
  loop-build|gpu-build|gpu-check-cpu)
    [ $# -eq 3 ] || fail "${2:-}" "usage: run.sh $CMD MODEL PREC"
    MODEL="$2"; PREC="$3"
    check_prec "$PREC" || fail "$MODEL" "PREC must be f64|f32|mixed, not '$PREC'"
    load_schedule "$MODEL"
    DOUBLE_KEY=""; [ "$PREC" = mixed ] && DOUBLE_KEY=", \"double\": $(jstr "$S_DOUBLE")"
    case "$CMD" in
      loop-build) loop_build
        ok_json "$MODEL" "\"precision\": \"$PREC\", \"generate_s\": $GEN_S, \"build_s\": $BUILD_S, \"generator_build_s\": $(cat "$BUILD/tools/gen.build_s" 2>/dev/null || echo null)$DOUBLE_KEY" ;;
      gpu-build) gpu_build
        ok_json "$MODEL" "\"route\": \"cuda-cpp-hosted\", \"precision\": \"$PREC\", \"switches\": {\"PILOT_F32_REDUCE\": $F32_REDUCE, \"PILOT_ROUND_F64\": $PILOT_ROUND_F64}, \"generate_s\": $GEN_S, \"build_s\": $BUILD_S, \"nvrtc\": $NVRTC_JSON$DOUBLE_KEY" ;;
      gpu-check-cpu) gpu_check
        ok_json "$MODEL" "\"precision\": \"$PREC\", \"checks\": $CHECKS_JSON, \"out\": $(jstr "$BUILD/check/${MODEL}_${PREC}"), \"note\": \"No GPU execution was done in the cloud: the real driver path of gpu-run is unexercised without a GPU (a mock libcuda.so.1 runs it on the CPU).\"" ;;
    esac
    ;;
  data-prep)
    [ $# -eq 3 ] || fail "${2:-}" "usage: run.sh data-prep MODEL OUT"
    MODEL="$2"; OUT="$3"
    load_schedule "$MODEL"
    data_prep
    ok_json "$MODEL" "\"out\": $(jstr "$OUT"), \"prepare_s\": $PREP_S, \"prep_tool_build_s\": $(cat "$BUILD/tools/$(case "$MODEL" in dv01*) echo myga;; *) echo "$MODEL";; esac)_data.build_s" 2>/dev/null || echo null), \"files\": $NFILES, \"shipped_fields\": $SHIPPED_JSON, \"models\": $(jstr "$MODELS"), \"note\": \"loop-run, gpu-run and gpu-check-cpu now read this folder (build/inputs_$MODEL.env)\""
    ;;
  gpu-routes)
    ok_json "" "\"routes\": [{\"route\": \"cuda-cpp-hosted\", \"default\": true, \"detail\": \"CUDA C++ generated from the schedule by the Codon generator, NVRTC 13.0 to PTX, hosted by a Codon program through the CUDA driver API (libcuda.so.1)\"}], \"not_available\": [{\"route\": \"codon-native (@gpu.kernel)\", \"reason\": \"the pinned Codon 0.20.8 toolchain is built with LLVM_TARGETS_TO_BUILD=X86; @gpu needs the nvptx64 target (see REPORT.md)\"}]"
    ;;
  loop-run)
    [ $# -eq 6 ] || fail "${2:-}" "usage: run.sh loop-run MODEL BOOK WORKERS PREC OUT"
    MODEL="$2"; BOOK="$3"; W="$4"; PREC="$5"; OUT="$6"
    check_book "$BOOK" || fail "$MODEL" "BOOK must be shipped|timing|twins1050|N, not '$BOOK'"
    [[ "$W" =~ ^[0-9]+$ ]] && [ "$W" -ge 1 ] || fail "$MODEL" "WORKERS must be an integer >= 1, not '$W'"
    check_prec "$PREC" || fail "$MODEL" "PREC must be f64|f32|mixed, not '$PREC'"
    D="$BUILD/loop_${MODEL}_${PREC}"
    [ -x "$D/loop" ] && [ -f "$D/run.env" ] || fail "$MODEL" "not built: ./run.sh loop-build $MODEL $PREC"
    stamp_ok loop "$D" || fail "$MODEL" "stale build (its sources or switches changed since): ./run.sh loop-build $MODEL $PREC"
    # shellcheck disable=SC1091
    . "$D/run.env"          # INPUTS, NESTED (written by loop-build)
    resolve_inputs "$MODEL"
    [ "$NESTED" = 1 ] && [ "$BOOK" = timing ] && BOOK=twins1050
    mkdir -p "$OUT" || fail "$MODEL" "cannot create $OUT"
    OUT="$(cd "$OUT" && pwd)"
    export OMP_NUM_THREADS="$W"
    # opt-in (speed round, ideas bulletin 1 #9): one worker per physical core through libomp's places. Off by default:
    # on the 4-vCPU cloud machine (no SMT) it was 8% slower at 4 workers; meant for an SMT machine such as the laptop
    if [ "${PILOT_BIND_CORES:-0}" = 1 ]; then export OMP_PLACES="${OMP_PLACES:-cores}" OMP_PROC_BIND="${OMP_PROC_BIND:-spread}"; fi
    run_bin "$MODEL" "\"book\": \"$BOOK\", \"workers\": $W, \"precision\": \"$PREC\", \"inputs\": $(jstr "$INPUTS")" \
      "$D/loop" "$INPUTS" "$BOOK" "$W" "$OUT" "$REPS"
    ;;
  gpu-run)
    [ $# -eq 5 ] || fail "${2:-}" "usage: run.sh gpu-run MODEL BOOK PREC OUT"
    MODEL="$2"; BOOK="$3"; PREC="$4"; OUT="$5"
    ROUTE="${PILOT_GPU_ROUTE:-cuda-cpp-hosted}"
    [ "$ROUTE" = cuda-cpp-hosted ] || fail "$MODEL" "unknown PILOT_GPU_ROUTE '$ROUTE'; routes: cuda-cpp-hosted"
    check_book "$BOOK" || fail "$MODEL" "BOOK must be shipped|timing|twins1050|N, not '$BOOK'"
    check_prec "$PREC" || fail "$MODEL" "PREC must be f64|f32|mixed, not '$PREC'"
    D="$BUILD/gpu_${MODEL}_${PREC}"
    [ -x "$D/gpuhost" ] && [ -f "$D/run.env" ] || fail "$MODEL" "not built: ./run.sh gpu-build $MODEL $PREC"
    stamp_ok gpu "$D" || fail "$MODEL" "stale build (its sources or switches changed since): ./run.sh gpu-build $MODEL $PREC"
    # shellcheck disable=SC1091
    . "$D/run.env"          # INPUTS, NESTED, NVRTC_S (written by gpu-build)
    resolve_inputs "$MODEL"
    [ "$NESTED" = 1 ] && [ "$BOOK" = timing ] && BOOK=twins1050
    mkdir -p "$OUT" || fail "$MODEL" "cannot create $OUT"
    OUT="$(cd "$OUT" && pwd)"
    if [ "${PILOT_DEVICE_ROUTE:-}" = sim ]; then DEV=cpu; IMG="$D/shim.so"; RT="cuda-cpp-hosted (CPU shim)"
    else DEV=cuda; IMG="$D/kernel.ptx"; RT="cuda-cpp-hosted"; fi
    cp "$D/kernel.ptx" "$OUT/kernel.ptx" 2>/dev/null || true     # (e) the PTX run, kept with the results
    export PILOT_NVRTC_S="$NVRTC_S"
    run_bin "$MODEL" "\"route\": \"$RT\", \"book\": \"$BOOK\", \"precision\": \"$PREC\", \"ptx\": $(jstr "$OUT/kernel.ptx"), \"inputs\": $(jstr "$INPUTS")" \
      "$D/gpuhost" "$DEV" "$IMG" "$INPUTS" "$BOOK" "$OUT" "$REPS"
    ;;
  *)
    fail "" "usage: run.sh loop-build MODEL PREC | loop-run MODEL BOOK WORKERS PREC OUT | gpu-build MODEL PREC | gpu-run MODEL BOOK PREC OUT | gpu-check-cpu MODEL PREC | gpu-routes | data-prep MODEL OUT"
    ;;
esac
