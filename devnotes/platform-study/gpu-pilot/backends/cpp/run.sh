#!/usr/bin/env bash
# The C/C++ candidate (platform id `cpp`): the commands of BACKEND-TASK. Each prints one JSON object on its last line.
#
#   ./run.sh loop-build MODEL PREC            generate (Python, build time only) + compile + link the host program
#   ./run.sh data-prep MODEL OUT              the data layer (C++): the stored model's CSVs -> OUT (data.json, data/)
#   ./run.sh loop-run MODEL BOOK WORKERS PREC OUT
#   ./run.sh gpu-build MODEL PREC             NVRTC -> PTX (compute_86)
#   ./run.sh gpu-run MODEL BOOK PREC OUT      CUDA driver API (needs an NVIDIA GPU and driver)
#   ./run.sh gpu-check-cpu MODEL PREC         no GPU: PTX, sm_86 cubin, the kernel code on the CPU in GPU order
#   ./run.sh gpu-routes
#
# Run time: build/MODEL/PREC/bin/pilot, a C++ program; no Python. Build time: python3 runs gen.py (the schedule ->
# model.h, meta.h, as on every platform). The pilot's checkers and precision test (Python scripts of the pilot) are
# run by gpu-check-cpu as external tools.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD="${PILOT_BUILD_DIR:-$HERE/build}"
CXX="${CXX:-g++}"
# CPU loop form, the owner's R1 (optimal settings): host instruction set (-march=native), GCC's highest standard
# optimisation (-O3), floating-point contraction ON (GCC's default, -ffp-contract=fast in the GNU dialect: FMA fusion),
# link-time optimisation (-flto), no fast-math (-fno-fast-math: no reordering or simplification, the stable forms
# evaluated as written), no PGO. The GPU kernels keep NVRTC's default contraction (--fmad=true, rule R2).
CXXFLAGS="-std=gnu++17 -O3 -march=native -flto=auto -fno-fast-math -fno-math-errno -fopenmp${PILOT_CXXFLAGS_EXTRA:+ $PILOT_CXXFLAGS_EXTRA}"
PGO_DEFAULT=0          # profile-guided optimisation of the CPU loop: an option (see REPORT, "Settings used for the benchmark")
export PILOT_CUDA_LIBS="${PILOT_CUDA_LIBS:-$HERE/.deps/lib}"

json_err() { printf '{"platform": "cpp", "command": "%s", "model": "%s", "ok": false, "error": "%s"}\n' "$1" "$2" "$3"; }
now() { date +%s.%N; }
sub() { awk -v a="$1" -v b="$2" 'BEGIN { printf "%.3f", a - b }'; }

build() {   # build MODEL PREC -> prints the JSON of loop-build
    local model=$1 prec=$2 d="$BUILD/$1/$2/bin" t0 t1 t2 t3
    rm -rf "$d"; mkdir -p "$d"
    t0=$(now)
    if ! python3 "$HERE/gen.py" "$model" "$prec" "$d" >"$d/gen.log" 2>&1; then
        json_err loop-build "$model" "generate failed: $(tail -c 400 "$d/gen.log" | tr '\n"' '  ')"; return 1; fi
    cp "$HERE/pyrt.h" "$d/"
    local drv=kernel_driver.cuh
    grep -q '^#define META_NESTED 1' "$d/meta.h" && drv=kernel_dv01.cuh
    # switches, both on by default (BACKEND-TASK, after the precision study): PILOT_RED_F64=1 turns 5a off (the f32
    # build's in-block reduction in binary64), PILOT_ROUND_F64=1 turns 5b off (f32 rounding through binary64)
    local defs=""
    [ -n "${PILOT_RED_F64:-}" ] && defs="$defs -DPILOT_RED_F64"
    [ -n "${PILOT_ROUND_F64:-}" ] && defs="$defs -DPILOT_ROUND_F64"
    # speed round, CPU only: PILOT_NO_BOUNDS=1 (analysis only) drops the index and history-window range checks (INDEX,
    # HIST flags; off by the coordinator's ruling); PILOT_CPU_NOFORCEINLINE=1 restores plain `static inline`
    [ -n "${PILOT_NO_BOUNDS:-}" ] && defs="$defs -DPILOT_NO_BOUNDS"
    [ -n "${PILOT_CPU_NOFORCEINLINE:-}" ] && defs="$defs -DPILOT_CPU_NOFORCEINLINE"
    [ -n "${PILOT_CPU_LIBM_POW:-}" ] && defs="$defs -DPILOT_CPU_LIBM_POW"
    [ -n "${PILOT_NO_MONTHG:-}" ] && defs="$defs -DPILOT_NO_MONTHG"
    { echo '#define PILOT_GPU 1'; for x in $defs; do echo "#define ${x#-D} 1"; done
      grep '^#define PILOT_PREC_' "$d/model.h"; cat "$HERE/pyrt.h"; grep -v '#include "pyrt.h"' "$d/model.h"
      cat "$HERE/$drv"; } > "$d/kernel.cu"
    t1=$(now)
    if ! $CXX $CXXFLAGS $defs -DPILOT_CFLAGS="\"$CXXFLAGS$defs\"" -I"$d" -I"$HERE/host" -c "$HERE/host/pilot.cpp" -o "$d/pilot.o" >"$d/build.log" 2>&1; then
        json_err loop-build "$model" "compile failed: $(grep -m3 error "$d/build.log" | tr '\n"' '  ')"; return 1; fi
    t2=$(now)
    if ! $CXX $CXXFLAGS "$d/pilot.o" -ldl -o "$d/pilot" >>"$d/build.log" 2>&1; then
        json_err loop-build "$model" "link failed"; return 1; fi
    t3=$(now)
    # Profile-guided optimisation (GCC's -fprofile-generate / -fprofile-use), PILOT_PGO=1 (default PGO_DEFAULT): the
    # build above is instrumented, trained on the shipped book only (1 worker, one pass), then rebuilt with the
    # profile. Its whole time, training included, is in build_s and wall_s.
    local pgo=off ptrain=0 t4="$t3"
    if [ "${PILOT_PGO:-$PGO_DEFAULT}" = 1 ]; then
        pgo=on
        local prof="$d/pgo-profile" pf; mkdir -p "$prof"
        pf="-fprofile-generate=$prof"
        $CXX $CXXFLAGS $pf $defs -DPILOT_CFLAGS="\"$CXXFLAGS$defs\"" -I"$d" -I"$HERE/host" -c "$HERE/host/pilot.cpp" -o "$d/pilot.o" >>"$d/build.log" 2>&1 \
            && $CXX $CXXFLAGS $pf "$d/pilot.o" -ldl -o "$d/pilot" >>"$d/build.log" 2>&1 || { json_err loop-build "$model" "PGO instrumented build failed"; return 1; }
        data "$model" || { json_err loop-build "$model" "data-prep failed (PGO training)"; return 1; }
        local ts; ts=$(now)
        PILOT_REPS=1 "$d/pilot" loop-run shipped 1 "$d/pgo-train-out" >"$d/pgo-train.log" 2>&1 || { json_err loop-build "$model" "PGO training run failed"; return 1; }
        ptrain=$(sub "$(now)" "$ts")
        pf="-fprofile-use=$prof -fprofile-partial-training -Wno-missing-profile"
        $CXX $CXXFLAGS $pf $defs -DPILOT_CFLAGS="\"$CXXFLAGS -fprofile-use$defs\"" -I"$d" -I"$HERE/host" -c "$HERE/host/pilot.cpp" -o "$d/pilot.o" >>"$d/build.log" 2>&1 \
            && $CXX $CXXFLAGS $pf "$d/pilot.o" -ldl -o "$d/pilot" >>"$d/build.log" 2>&1 || { json_err loop-build "$model" "PGO optimised build failed"; return 1; }
        rm -rf "$d/pgo-train-out"
        t4=$(now)
    fi
    printf '{"platform": "cpp", "command": "loop-build", "model": "%s", "ok": true, "error": null, "precision": "%s", "generate_s": %s, "compile_s": %s, "link_s": %s, "build_s": %s, "wall_s": %s, "pgo": "%s", "pgo_train_s": %s, "switches": "%s", "toolchain": {"cxx": "%s", "cxxflags": "%s"}}\n' \
        "$model" "$prec" "$(sub "$t1" "$t0")" "$(sub "$t2" "$t1")" "$(sub "$t3" "$t2")" \
        "$(sub "$t4" "$t1")" "$(sub "$t4" "$t0")" "$pgo" "$ptrain" "${defs:- (defaults: 5a on, 5b on)}" "$($CXX --version | head -1)" "$CXXFLAGS"
}

ensure() { [ -x "$BUILD/$1/$2/bin/pilot" ] || build "$1" "$2" >/dev/null; data "$1"; }

# ---- the data layer (C++; no Python): the stored model's CSVs -> a prepared folder the host program reads
PILOT_MODELS="${PILOT_MODELS:-$HERE/../../../../../../modelx-benchmark-toolkit/pilot-package/models}"
SHIPPED_DV01="${PILOT_SHIPPED_DV01:-$HERE/../../../round2/pilot-inputs/dv01}"
dataprep_bin() {
    local b="$BUILD/dataprep/dataprep"
    if [ ! -x "$b" ] || [ -n "$(find "$HERE/data" "$HERE/host/json.h" -newer "$b" 2>/dev/null)" ]; then
        mkdir -p "$BUILD/dataprep"
        $CXX -std=gnu++17 -O2 -o "$b" "$HERE"/data/*.cpp >"$BUILD/dataprep/build.log" 2>&1 || return 1
    fi
    echo "$b"
}
data_prep() {   # data_prep MODEL OUT
    local b; b=$(dataprep_bin) || { json_err data-prep "$1" "dataprep build failed: $(tail -c 300 "$BUILD/dataprep/build.log" | tr '\n"' '  ')"; return 1; }
    "$b" prepare "$1" "$PILOT_MODELS" "$2" "$SHIPPED_DV01"
}
data() {        # the model's prepared folder for the run commands (made once; PILOT_DATA overrides)
    if [ -z "${PILOT_DATA:-}" ]; then
        export PILOT_DATA="$BUILD/$1/data"
        [ -f "$PILOT_DATA/data.json" ] || data_prep "$1" "$PILOT_DATA" >/dev/null || return 1
    fi
}

cmd="${1:-}"; shift || true
case "$cmd" in
    loop-build) build "$1" "$2" ;;
    data-prep) data_prep "$1" "$2" ;;
    loop-run) ensure "$1" "$4" && exec "$BUILD/$1/$4/bin/pilot" loop-run "$2" "$3" "$5" ;;
    gpu-build) ensure "$1" "$2" && exec "$BUILD/$1/$2/bin/pilot" gpu-build ;;
    gpu-run) ensure "$1" "$3" && exec "$BUILD/$1/$3/bin/pilot" gpu-run "$2" "$4" ;;
    gpu-check-cpu) ensure "$1" "$2" && exec "$BUILD/$1/$2/bin/pilot" gpu-check-cpu ;;
    gpu-ptx-f64) ensure "$1" "$2" && exec "$BUILD/$1/$2/bin/pilot" gpu-ptx-f64 ;;      # analysis: f64 in the PTX
    gpu-routes) echo '{"platform": "cpp", "command": "gpu-routes", "ok": true, "error": null, "routes": [{"route": "cuda-cpp-native", "library": "NVRTC C API + CUDA driver API, from C++ (loaded with dlopen)", "default": true, "native": true}]}' ;;
    *) json_err "$cmd" "" "unknown command"; exit 2 ;;
esac
