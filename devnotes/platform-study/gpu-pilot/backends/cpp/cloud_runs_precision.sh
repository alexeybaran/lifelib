#!/usr/bin/env bash
# Published double sets (lifelib b1cb970): every model in f64, f32 and mixed, loop and GPU form (checked on the CPU);
# precision tests (precision_check.py, --json) of f32 and mixed against this back end's f64, per book. Into
# results/cloud/precision/.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="$HERE/results/cloud/precision"; O="${CLOUD_OUT:-$HERE/build/cloud_out}/precision"; PC="$HERE/../precision/precision_check.py"
mkdir -p "$R" "$O"
j() { "$HERE/run.sh" "$@" 2>>"$R/stderr.log" | tail -n 1; }
for m in myga ulsg va dv01_25bp; do
  for p in f64 f32 mixed; do
    j loop-build $m $p > "$R/loop-build_${m}_${p}.json"
    if [ $m = dv01_25bp ]; then
      j loop-run $m shipped 1 $p "$O/${m}_${p}_shipped" > "$R/loop-run_${m}_shipped_1_${p}.json"
      for w in 1 4; do j loop-run $m twins1050 $w $p "$O/${m}_${p}_twins_$w" > "$R/loop-run_${m}_twins1050_${w}_${p}.json"; done
    else
      j loop-run $m shipped 1 $p "$O/${m}_${p}" > "$R/loop-run_${m}_shipped_1_${p}.json"
      for w in 1 4; do j loop-run $m timing $w $p "$O/${m}_${p}_t$w" > "$R/loop-run_${m}_timing_${w}_${p}.json"; done
      cp "$O/${m}_${p}_t1/"* "$O/${m}_${p}/"        # one folder: shipped results + timing totals (1 worker)
    fi
  done
  for p in f64 f32 mixed; do j gpu-check-cpu $m $p > "$R/gpu-check-cpu_${m}_${p}.json"; done
  for p in f32 mixed; do
    if [ $m = dv01_25bp ]; then
      python3 "$PC" $m "$O/${m}_f64_shipped" "$O/${m}_${p}_shipped" --json "$R/precision_loop_${m}_${p}_shipped.json" > "$R/precision_loop_${m}_${p}_shipped.txt" 2>&1
      python3 "$PC" $m "$O/${m}_f64_twins_1" "$O/${m}_${p}_twins_1" --json "$R/precision_loop_${m}_${p}_twins1050.json" > "$R/precision_loop_${m}_${p}_twins1050.txt" 2>&1
    else
      python3 "$PC" $m "$O/${m}_f64" "$O/${m}_${p}" --json "$R/precision_loop_${m}_${p}.json" > "$R/precision_loop_${m}_${p}.txt" 2>&1
    fi
  done
done
echo done
