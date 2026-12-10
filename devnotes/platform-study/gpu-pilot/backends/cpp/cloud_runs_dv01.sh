#!/usr/bin/env bash
# Stage 2 (DV01): every command this back end can run without a GPU, in f64, f32 and mixed (the double set of
# dv01_double.txt); the JSON of each into results/cloud/dv01/.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="$HERE/results/cloud/dv01"; O="${CLOUD_OUT:-$HERE/build/cloud_out}/dv01"; IN="$HERE/../../../round2/pilot-inputs"
mkdir -p "$R" "$O"
j() { "$HERE/run.sh" "$@" 2>>"$R/stderr.log" | tail -n 1; }
N=${DV01_N:-4200}
for p in f64 f32 mixed; do
  j loop-build dv01 $p > "$R/loop-build_dv01_${p}.json"
  j loop-run dv01 shipped 1 $p "$O/loop_${p}_shipped" > "$R/loop-run_dv01_shipped_1_${p}.json"
  for w in 1 4; do j loop-run dv01 twins1050 $w $p "$O/loop_${p}_twins_$w" > "$R/loop-run_dv01_twins1050_${w}_${p}.json"; done
  j loop-run dv01 $N 4 $p "$O/loop_${p}_$N" > "$R/loop-run_dv01_${N}_4_${p}.json"
  j gpu-build dv01 $p > "$R/gpu-build_dv01_${p}.json"
done
for p in f64 f32 mixed; do
  j gpu-check-cpu dv01 $p > "$R/gpu-check-cpu_dv01_${p}.json"
  python3 "$IN/check_outputs.py" shipped "$O/loop_${p}_shipped" "$IN" > "$R/check_loop_${p}_shipped.txt" 2>&1
  for w in 1 4; do python3 "$IN/check_outputs.py" twins1050 "$O/loop_${p}_twins_$w" "$IN" > "$R/check_loop_${p}_twins1050_$w.txt" 2>&1; done
done
for p in f32 mixed; do
  python3 "$HERE/../precision/precision_check.py" dv01 "$O/loop_f64_shipped" "$O/loop_${p}_shipped" > "$R/precision_loop_${p}_shipped.txt" 2>&1
  python3 "$HERE/../precision/precision_check.py" dv01 "$O/loop_f64_twins_1" "$O/loop_${p}_twins_1" > "$R/precision_loop_${p}_twins1050.txt" 2>&1
done
j gpu-run dv01 twins1050 f64 "$O/gpurun" > "$R/gpu-run_dv01_twins1050_f64.json"
echo done
