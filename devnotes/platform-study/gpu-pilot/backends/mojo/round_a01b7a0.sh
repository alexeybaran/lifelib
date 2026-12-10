#!/usr/bin/env bash
# The round on lifelib a01b7a0 (on 8bd26eb: stable forms, one-route CS01, scored dv01 at 1 bp, variants f64 and
# f32; f32 reduction within a block in float32 and rounding in the build's precision): builds, f64 checkers (loop and GPU form on the CPU), f32 precision tests,
# PTX float64 counts, loop times W1 and W4. Strictly sequential: no timing runs beside a build or a check.
# Writes results/cloud/ra01b7a0/.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="$HERE/results/cloud/ra01b7a0"; O="$HERE/build/r8"; mkdir -p "$R"
MODELS="${MODELS:-myga ulsg va dv01}"
PC="$HERE/../precision/precision_check.py"
export PILOT_PTXAS="${PILOT_PTXAS:-/tmp/claude-0/s/529420036554/scratchpad/gp/nvccx/nvidia/cuda_nvcc/bin/ptxas}"

# 1. default builds (5a and 5b on), checks, loop runs
for m in $MODELS; do
  for p in f64 f32; do
    "$HERE/run.sh" loop-build $m $p 2>/dev/null | tail -1 > "$R/loop-build_${m}_$p.json"
    "$HERE/run.sh" gpu-build $m $p 2>/dev/null | tail -1 > "$R/gpu-build_${m}_$p.json"
    "$HERE/run.sh" gpu-check-cpu $m $p 2>/dev/null | tail -1 > "$R/gpu-check-cpu_${m}_$p.json"
    rm -rf "$O/loop/$m/$p" "$O/loop4/$m/$p"
    case $m in
      dv01*)
        for b in shipped twins1050; do
          "$HERE/run.sh" loop-run $m $b 1 $p "$O/loop/$m/$p/$b" > "$R/loop-run_${m}_${b}_w1_$p.json"
        done
        "$HERE/run.sh" loop-run $m twins1050 4 $p "$O/loop4/$m/$p/twins1050" > "$R/loop-run_${m}_twins1050_w4_$p.json"
        if [ $p = f64 ]; then
          for b in shipped twins1050; do
            python3 "$HERE/../reference/dv01_expected/check_outputs.py" $b "$O/loop/$m/$p/$b" \
              "$HERE/../../../round2/pilot-inputs" > "$R/checker_loop_${m}_${b}_f64.txt" 2>&1
          done
        fi ;;
      *)
        "$HERE/run.sh" loop-run $m shipped 1 $p "$O/loop/$m/$p" > "$R/loop-run_${m}_shipped_w1_$p.json"
        "$HERE/run.sh" loop-run $m timing 1 $p "$O/loop/$m/$p" > "$R/loop-run_${m}_timing_w1_$p.json"
        "$HERE/run.sh" loop-run $m timing 4 $p "$O/loop4/$m/$p" > "$R/loop-run_${m}_timing_w4_$p.json" ;;
    esac
  done
  # the GPU form's outputs on the CPU, kept per variant for the precision tests
  for p in f64 f32; do rm -rf "$O/gpu/$m/$p"; mkdir -p "$O/gpu/$m"; cp -r "$HERE/build/check/$m/$p" "$O/gpu/$m/$p"; done
  cp "$(ls "$HERE"/build/gpu/$m/f32/kernel_sm86.ptx "$HERE"/build/gpu/$m/f32/kernels_sm86.ptx 2>/dev/null | head -1)" "$O/gpu/$m/after.ptx"
done

# 3. precision tests (f32 against the same form's f64)
for m in $MODELS; do
  for c in loop gpu; do
    case $c in
      loop) A="$O/loop/$m/f64"; Bd="$O/loop/$m/f32" ;;
      gpu) A="$O/gpu/$m/f64"; Bd="$O/gpu/$m/f32" ;;
    esac
    case $m in
      dv01*) for b in shipped twins1050; do
               python3 "$PC" $m "$A/$b" "$Bd/$b" --json "$R/precision_${c}_${m}_$b.json" > "$R/precision_${c}_${m}_$b.txt" 2>&1
             done ;;
      *) python3 "$PC" $m "$A" "$Bd" --json "$R/precision_${c}_${m}.json" > "$R/precision_${c}_${m}.txt" 2>&1 ;;
    esac
  done
done

# 4. PTX float64 counts (before = build/gpu/M/f32/before.ptx: the 8bd26eb schedules before the f32 reduction and rounding)
for m in $MODELS; do
  for f in "$HERE/build/gpu/$m/f32/before.ptx" "$O/gpu/$m/after.ptx"; do
    [ -f "$f" ] && { echo "== $m $(basename $f)"; python3 "$HERE/tools/ptx_f64.py" "$f"; }
  done
done > "$R/ptx_f64_counts.txt" 2>&1

# 5. dv01_25bp (optional extra) keeps working: f64 loop + GPU form on the CPU with its checker
m=dv01_25bp
"$HERE/run.sh" loop-build $m f64 2>/dev/null | tail -1 > "$R/loop-build_${m}_f64.json"
"$HERE/run.sh" gpu-build $m f64 2>/dev/null | tail -1 > "$R/gpu-build_${m}_f64.json"
"$HERE/run.sh" gpu-check-cpu $m f64 2>/dev/null | tail -1 > "$R/gpu-check-cpu_${m}_f64.json"
echo done > "$R/DONE"
