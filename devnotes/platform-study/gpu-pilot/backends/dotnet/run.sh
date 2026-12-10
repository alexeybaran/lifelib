#!/usr/bin/env bash
# The .NET back end of the neutral schedule (BACKEND-TASK.md section 4). Prints one JSON object on the last line.
#   ./run.sh loop-build MODEL PREC | loop-run MODEL BOOK WORKERS PREC OUT
#   ./run.sh gpu-build MODEL PREC  | gpu-run MODEL BOOK PREC OUT | gpu-check-cpu MODEL PREC | gpu-routes
# No Python anywhere: the generator (gen/Gen, C#) is built once, then generate, build and run are .NET and shell.
# gpu-check-cpu alone calls the evaluator's Python checkers and precision_check.py (PILOT_PYTHON, default python3).
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCHED="$(cd "$HERE/../schedule" && pwd)"
BUILD="${PILOT_BUILD_DIR:-$HERE/build}"
TC="$HERE/.toolchain"
if [ -x "$TC/dotnet/dotnet" ]; then export DOTNET_ROOT="$TC/dotnet"; export PATH="$DOTNET_ROOT:$PATH"; fi
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1
[ -d "$TC/nuget" ] && export NUGET_PACKAGES="$TC/nuget"
GEN="$HERE/gen/Gen/bin/Release/net10.0/Gen.dll"
ROUTE="${PILOT_GPU_ROUTE:-ilgpu-libdevice}"
RS=""; [ "$ROUTE" = ilgpu-software ] && RS="-software"     # each GPU route is its own build (gpu-PREC[-software])
cmd="${1:-}"; shift || true
now() { date +%s.%N; }
el() { awk -v a="$1" -v b="$2" 'BEGIN { printf "%.3f", b - a }'; }
fail() {  # fail COMMAND MODEL MESSAGE
  local msg; msg=$(printf '%s' "$3" | tr '\n\t"\\' '   /' | cut -c1-1500)
  printf '{"platform": "dotnet", "command": "%s", "model": "%s", "ok": false, "error": "%s"}\n' "$1" "$2" "$msg"; exit 1; }
toolchain() { echo ".NET SDK $(dotnet --version 2>/dev/null), C# (Roslyn), RyuJIT$1"; }
NB="-c Release -nologo -v q -p:UseSharedCompilation=false -nodeReuse:false"

gen_tool() {  # the generator, built once (sets GENB_S: its build time, 0 if already built)
  GENB_S=0
  if [ -f "$GEN" ] && [ -z "$(find "$HERE/gen/Gen" "$HERE/data" -name '*.cs' -newer "$GEN" 2>/dev/null)" ]; then return 0; fi
  local t0; t0=$(now)
  mkdir -p "$BUILD"
  dotnet build "$HERE/gen/Gen/Gen.csproj" $NB > "$BUILD/gen.log" 2>&1 \
    || { grep -E "error" "$BUILD/gen.log" | head -5 >&2; return 1; }
  GENB_S=$(el "$t0" "$(now)")
}

build() {  # build FORM MODEL PREC  -> sets GEN_S BUILD_S; project in $BUILD/MODEL/FORM-PREC[-software]
  # FORM emu: the loop form without the C library's expm1/log1p (LOOPFORM), the CPU emulation gpu-check-cpu compares
  # the kernels with (the kernels use the accurate forms of R.cs on ILGPU's CPU accelerator)
  local form=$1 m=$2 p=$3 d="$BUILD/$2/$1-$3"; [ "$form" = gpu ] && d="$d$RS"
  local gf=$form; [ "$form" = emu ] && gf=loop
  mkdir -p "$d"
  gen_tool || return 1
  local t0 t1 t2 main extra
  t0=$(now)
  dotnet "$GEN" "$SCHED/$m.json" "$p" "$gf" "$d/Model.g.cs" "$BUILD/$m/inputs_dir" 2> "$d/gen.log" || { cat "$d/gen.log" >&2; return 1; }
  t1=$(now)
  local lv=""; grep -q '"levels"' "$SCHED/$m.json" && lv="<Compile Include=\"$HERE/src/Levels$([ "$form" = gpu ] && echo Gpu).cs\" />"
  if [ "$gf" = loop ]; then main=Backend.LoopMain; extra="<Compile Include=\"$HERE/src/Loop.cs\" />$lv"
  else main=Backend.GpuMain; extra="<Compile Include=\"$HERE/src/Gpu.cs\" /><Compile Include=\"$HERE/src/PtxCount.cs\" /><PackageReference Include=\"ILGPU\" Version=\"1.5.3\" /><PackageReference Include=\"ILGPU.Algorithms\" Version=\"1.5.3\" />"; fi
  [ -n "$lv" ] && [ "$form" = gpu ] && extra="$extra$lv"
  local defs=""; [ -n "$lv" ] && defs="LEVELS"
  [ "$form" = loop ] && defs="$defs;LOOPFORM"
  [ "$form" = gpu ] && [ -z "$RS" ] && defs="$defs;LIBDEVICE"
  sed -e "s|@SRC@|$HERE/src|g" -e "s|@MAIN@|$main|" -e "s|@EXTRA@|$extra|" -e "s|@DEFS@|$defs|" "$HERE/src/Backend.csproj.in" > "$d/Backend.csproj"
  rm -f "$d/stamp"
  (cd "$d" && dotnet build $NB > "$d/build.log" 2>&1) || { grep -E "error" "$d/build.log" | head -20 >&2; return 1; }
  stamp "$form" "$m" "$p" > "$d/stamp"
  dotnet build-server shutdown > /dev/null 2>&1 || true
  t2=$(now); GEN_S=$(el "$t0" "$t1"); BUILD_S=$(el "$t1" "$t2")
}
# a build's stamp: the schedule, every source the build uses and the generation switches; a build whose stamp differs
# is stale and is rebuilt (a build folder kept from an earlier schedule must never run)
stamp() {  # stamp FORM MODEL PREC
  { cat "$SCHED/$2.json" "$HERE"/src/*.cs "$HERE/src/Backend.csproj.in" "$HERE"/gen/Gen/*.cs "$HERE"/data/*.cs
    echo "$1 $3 $RS hoist=${PILOT_HOIST:-} red64=${PILOT_RED64:-} round64=${PILOT_ROUND64:-}"; } | sha256sum | cut -c1-16; }
built() { local s=""; [ "$1" = gpu ] && s="$RS"; local d="$BUILD/$2/$1-$3$s"
  [ -f "$d/bin/Release/net10.0/Backend.dll" ] && [ -f "$BUILD/$2/inputs_dir" ] && [ "$(cat "$d/stamp" 2>/dev/null)" = "$(stamp "$1" "$2" "$3")" ]; }
# the inputs a run reads: the folder `./run.sh data-prep MODEL OUT` prepared natively, else the schedule's shipped one
inputs() { if [ -f "$BUILD/$1/prepared_dir" ]; then cat "$BUILD/$1/prepared_dir"; else cat "$BUILD/$1/inputs_dir"; fi; }
model_dir() {  # data-prep: the model folder (lifelib's uslib products, or PILOT_MODELS) and its recipe name
  local root="${PILOT_MODELS:-$HERE/../../../../../lifelib/libraries/uslib/products}"
  case "$1" in
    myga|dv01|dv01_25bp) echo "$root/fixed_deferred_annuity/MYGA_US_SEC MYGA_US_SEC" ;;
    ulsg) echo "$root/guaranteed_ul/ULSG_US_SEC ULSG_US_SEC" ;;
    va)   echo "$root/variable_annuity/VA_US_SEC VA_US_SEC" ;;
    *) return 1 ;;
  esac; }

# the variants are f64 and f32 (BACKEND-TASK, after the precision study: every published double set is empty);
# `mixed` runs the f32 build
pv() { if [ "$1" = mixed ]; then echo f32; else echo "$1"; fi; }

case "$cmd" in
  loop-build|gpu-build)
    m="$1"; p=$(pv "$2"); form=${cmd%-build}
    ef=$(mktemp); build "$form" "$m" "$p" 2> "$ef" > /dev/null || fail "$cmd" "$m" "build failed: $(cat "$ef")"; rm -f "$ef"
    route=""; [ "$form" = gpu ] && route=", \"route\": \"$ROUTE\""
    printf '{"platform": "dotnet", "command": "%s", "model": "%s", "ok": true, "error": null, "precision": "%s"%s, "generate_s": %s, "build_s": %s, "generator_build_s": %s, "memoised_sites": %s, "toolchain": "%s"}\n' \
      "$cmd" "$m" "$p" "$route" "$GEN_S" "$BUILD_S" "$GENB_S" "$(grep -o "[0-9]* call sites" "$BUILD/$m/$form-$p/gen.log" | cut -d" " -f1)" "$(toolchain ", generator gen/Gen (C#), ILGPU 1.5.3 for the gpu form")"
    ;;
  loop-run)
    m="$1"; book="$2"; w="$3"; p=$(pv "$4"); out="$5"; d="$BUILD/$m/loop-$p"
    if ! built loop "$m" "$p"; then ef=$(mktemp); build loop "$m" "$p" 2> "$ef" > /dev/null || fail "$cmd" "$m" "build failed: $(cat "$ef")"; fi
    mkdir -p "$out"
    dotnet "$d/bin/Release/net10.0/Backend.dll" "$(inputs "$m")" "$book" "$w" "$(cd "$out" && pwd)" "$m" || exit 1
    ;;
  gpu-check-cpu)
    m="$1"; p=$(pv "$2"); d="$BUILD/$m/gpu-$p$RS"; l="$BUILD/$m/emu-$p"
    out="$BUILD/$m/gpu-$p/check"; [ "$ROUTE" != ilgpu-libdevice ] && out="$out-$ROUTE"
    for f in gpu emu; do
      if ! built $f "$m" "$p"; then ef=$(mktemp); build $f "$m" "$p" 2> "$ef" > /dev/null || fail "$cmd" "$m" "build failed: $(cat "$ef")"; fi
    done
    rm -rf "$out"; mkdir -p "$out/emu"; IN=$(inputs "$m")
    PILOT_GPU_ROUTE=$ROUTE PILOT_REPS=0 dotnet "$d/bin/Release/net10.0/Backend.dll" gpu-check-cpu "$IN" check "$out" "$m" "$HERE" > "$out/acc.json" 2> "$out/acc.err"
    W=$(nproc)
    if grep -q '"levels"' "$SCHED/$m.json"; then   # DV01: the CPU loop form's shipped book to compare with
      dotnet "$l/bin/Release/net10.0/Backend.dll" "$IN" shipped 1 "$out/emu" "$m" > "$out/emu_shipped.json" 2>&1
    else
      for b in shipped timing 256; do dotnet "$l/bin/Release/net10.0/Backend.dll" "$IN" $b $W "$out/emu" "$m" gpu-order > "$out/emu_$b.json" 2>&1; done
    fi
    dotnet "$GEN" check-cpu "$m" "$p" "$out" "$HERE" || fail "$cmd" "$m" "Gen check-cpu failed"
    ;;
  gpu-run)
    m="$1"; book="$2"; p=$(pv "$3"); out="$4"; d="$BUILD/$m/gpu-$p$RS"
    if ! built gpu "$m" "$p"; then ef=$(mktemp); build gpu "$m" "$p" 2> "$ef" > /dev/null || fail "$cmd" "$m" "build failed: $(cat "$ef")"; fi
    mkdir -p "$out"
    PILOT_GPU_ROUTE=$ROUTE dotnet "$d/bin/Release/net10.0/Backend.dll" "$cmd" "$(inputs "$m")" "$book" "$(cd "$out" && pwd)" "$m" "$HERE" || exit 1
    ;;
  data-prep)   # ./run.sh data-prep MODEL OUT: the task P2 native data layer (C#), from the model folder and its CSVs
    m="$1"; out="$2"; mkdir -p "$out" "$BUILD/$m"; out=$(cd "$out" && pwd)
    read -r MD RN < <(model_dir "$m") || fail "$cmd" "$m" "no data layer recipe for $m"
    gen_tool || fail "$cmd" "$m" "generator tool build failed"
    t0=$(now)
    r=$(dotnet "$GEN" data-prep "$SCHED/$m.json" "$MD" "$HERE/data/$RN.data.json" "$HERE/data/$RN.refs.json" "$out" 2>&1) || fail "$cmd" "$m" "$r"
    t1=$(now)
    echo "$out" > "$BUILD/$m/prepared_dir"
    printf '{"platform": "dotnet", "command": "data-prep", "model": "%s", "ok": true, "error": null, "process_s": %s, "result": %s}\n' "$m" "$(el "$t0" "$t1")" "$(echo "$r" | tail -1)"
    ;;
  gpu-routes)
    printf '{"platform": "dotnet", "command": "gpu-routes", "model": null, "ok": true, "error": null, "routes": [{"route": "ilgpu-libdevice", "native": true, "library": "ILGPU 1.5.3 + ILGPU.Algorithms 1.5.3 + NVIDIA libdevice through libNVVM (nvidia-nvvm 13.5.79 wheel, unpacked by setup.sh)", "pow": "libdevice __nv_pow / __nv_powf", "default": true}, {"route": "ilgpu-software", "native": true, "library": "ILGPU 1.5.3 + ILGPU.Algorithms 1.5.3", "pow": "ILGPU.Algorithms XMath.Pow (software)", "select": "PILOT_GPU_ROUTE=ilgpu-software", "default": false}]}\n'
    ;;
  *) sed -n '2,6p' "$0"; exit 2 ;;
esac
