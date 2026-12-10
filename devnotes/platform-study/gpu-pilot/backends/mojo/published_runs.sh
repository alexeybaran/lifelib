#!/usr/bin/env bash
# The round on the published double sets (lifelib b1cb970): every model and precision, loop and GPU forms (GPU
# checked on the CPU), loop timings, and the precision tests of both forms. Writes results/cloud/published/.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="$HERE/results/cloud/published"; O="$HERE/build/pub"; mkdir -p "$R"
MODELS="${MODELS:-myga ulsg va dv01_25bp}"
for m in $MODELS; do
  for p in f64 f32 mixed; do
    "$HERE/run.sh" loop-build $m $p 2>/dev/null | tail -1 > "$R/loop-build_${m}_$p.json"
    "$HERE/run.sh" gpu-build $m $p 2>/dev/null | tail -1 > "$R/gpu-build_${m}_$p.json"
    "$HERE/run.sh" gpu-check-cpu $m $p 2>/dev/null | tail -1 > "$R/gpu-check-cpu_${m}_$p.json"
    rm -rf "$O/loop/$m/$p"
    case $m in
      dv01*)
        "$HERE/run.sh" loop-run $m shipped 1 $p "$O/loop/$m/$p/shipped" > "$R/loop-run_${m}_shipped_w1_$p.json"
        "$HERE/run.sh" loop-run $m twins1050 1 $p "$O/loop/$m/$p/twins1050" > "$R/loop-run_${m}_twins1050_w1_$p.json"
        "$HERE/run.sh" loop-run $m twins1050 4 $p "$O/loop/$m/$p/twins4" > "$R/loop-run_${m}_twins1050_w4_$p.json" ;;
      *)
        "$HERE/run.sh" loop-run $m shipped 1 $p "$O/loop/$m/$p" > "$R/loop-run_${m}_shipped_w1_$p.json"
        "$HERE/run.sh" loop-run $m timing 1 $p "$O/loop/$m/$p" > "$R/loop-run_${m}_timing_w1_$p.json"
        "$HERE/run.sh" loop-run $m timing 4 $p "$O/loop4/$m/$p" > "$R/loop-run_${m}_timing_w4_$p.json" ;;
    esac
  done
done
PC="$HERE/../precision/precision_check.py"
for m in $MODELS; do
  for p in f32 mixed; do
    for form in loop gpu; do
      if [ $form = loop ]; then A="$O/loop/$m/f64"; B="$O/loop/$m/$p"; else A="$HERE/build/check/$m/f64"; B="$HERE/build/check/$m/$p"; fi
      case $m in
        dv01*) for b in shipped twins1050; do python3 "$PC" $m "$A/$b" "$B/$b" --json "$R/precision_${form}_${m}_${p}_$b.json" > "$R/precision_${form}_${m}_${p}_$b.txt" 2>&1; done ;;
        *) python3 "$PC" $m "$A" "$B" --json "$R/precision_${form}_${m}_$p.json" > "$R/precision_${form}_${m}_$p.txt" 2>&1 ;;
      esac
    done
  done
done
echo done
