#!/usr/bin/env bash
# Every command this back end can run without a GPU, on every model and precision; the JSON of each into
# results/cloud/ (the cloud machine's numbers, labelled as such in REPORT.md).
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="$HERE/results/cloud"; O="${CLOUD_OUT:-$HERE/build/cloud_out}"
mkdir -p "$R" "$O"
j() { "$HERE/run.sh" "$@" 2>>"$R/stderr.log" | tail -n 1; }
for m in myga ulsg va; do
  for p in f64 f32 mixed; do
    j loop-build $m $p > "$R/loop-build_${m}_${p}.json"
    j loop-run $m shipped 1 $p "$O/loop_${m}_${p}" > "$R/loop-run_${m}_shipped_1_${p}.json"
    for w in 1 4; do j loop-run $m timing $w $p "$O/loop_${m}_${p}_t$w" > "$R/loop-run_${m}_timing_${w}_${p}.json"; done
    cp "$O/loop_${m}_${p}_t1/"* "$O/loop_${m}_${p}/"
    j gpu-build $m $p > "$R/gpu-build_${m}_${p}.json"
  done
  for p in f64 f32 mixed; do j gpu-check-cpu $m $p > "$R/gpu-check-cpu_${m}_${p}.json"; done
  for p in f32 mixed; do
    python3 "$HERE/../precision/precision_check.py" $m "$O/loop_${m}_f64" "$O/loop_${m}_${p}" > "$R/precision_loop_${m}_${p}.txt" 2>&1
  done
done
j gpu-routes > "$R/gpu-routes.json"
j gpu-run myga shipped f32 "$O/gpurun" > "$R/gpu-run_myga_shipped_f32.json"
for m in myga ulsg va; do for p in f64 f32 mixed; do
  i=$m; [ $m = ulsg ] && i=unseen
  python3 "$HERE/../../../round2/$i-inputs/check_$i.py" shipped "$O/loop_${m}_${p}" "$HERE/../../../round2/$i-inputs" > "$R/check_loop_${m}_${p}_shipped.txt" 2>&1
  python3 "$HERE/../../../round2/$i-inputs/check_$i.py" timing "$O/loop_${m}_${p}_t4" "$HERE/../../../round2/$i-inputs" > "$R/check_loop_${m}_${p}_timing4.txt" 2>&1
done; done
j loop-run myga 100000 4 f32 "$O/n100k" > "$R/loop-run_myga_100000_4_f32.json"
echo done
