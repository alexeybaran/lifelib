#!/usr/bin/env bash
# After the precision study (lifelib 8bd26eb): f64 and f32 for MYGA, ULSG, VA and DV01 (1 bp, scored), plus
# dv01_25bp f64 (optional). Checkers in f64, loop and GPU form (CPU run); precision tests in f32 with 5a on (default)
# and off (PILOT_RED_F64=1, separate build folder); float64 instructions in each f32 kernel's PTX before (5a and 5b
# off) and after (both on); loop times f64 and f32 on 1 and 4 workers. Into results/cloud/study/.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="$HERE/results/cloud/study"; O="${CLOUD_OUT:-$HERE/build/cloud_out}/study"; PC="$HERE/../precision/precision_check.py"
B="$HERE/build"; ALT="$HERE/build_alt"
mkdir -p "$R" "$O"
j() { "$HERE/run.sh" "$@" 2>>"$R/stderr.log" | tail -n 1; }
checker() {   # checker MODEL BOOK OUT
    case $1 in
        myga) python3 "$HERE/../../../round2/myga-inputs/check_myga.py" $2 "$3" "$HERE/../../../round2/myga-inputs" ;;
        ulsg) python3 "$HERE/../../../round2/unseen-inputs/check_unseen.py" $2 "$3" "$HERE/../../../round2/unseen-inputs" ;;
        va)   python3 "$HERE/../../../round2/va-inputs/check_va.py" $2 "$3" "$HERE/../../../round2/va-inputs" ;;
        dv01) python3 "$HERE/../reference/dv01_expected/check_outputs.py" $2 "$3" "$HERE/../../../round2/pilot-inputs" ;;
        dv01_25bp) python3 "$HERE/../reference/dv01_25bp_expected/check_outputs.py" $2 "$3" "$HERE/../reference/dv01_25bp_expected" ;;
    esac
}
for m in myga ulsg va dv01; do
  big=timing; [ $m = dv01 ] && big=twins1050
  for p in f64 f32; do
    rm -rf "$B/$m/$p"
    j loop-build $m $p > "$R/loop-build_${m}_${p}.json"
    j loop-run $m shipped 1 $p "$O/${m}_${p}_shipped" > "$R/loop-run_${m}_shipped_1_${p}.json"
    for w in 1 4; do j loop-run $m $big $w $p "$O/${m}_${p}_${big}_$w" > "$R/loop-run_${m}_${big}_${w}_${p}.json"; done
    j gpu-check-cpu $m $p > "$R/gpu-check-cpu_${m}_${p}.json"
  done
  { checker $m shipped "$O/${m}_f64_shipped"; checker $m $big "$O/${m}_f64_${big}_1"; checker $m $big "$O/${m}_f64_${big}_4"; } > "$R/check_loop_${m}_f64.txt" 2>&1
  # precision, loop form, f32 vs f64
  if [ $m = dv01 ]; then
    for b in shipped twins1050_1; do
      python3 "$PC" dv01 "$O/dv01_f64_$b" "$O/dv01_f32_$b" --json "$R/precision_loop_dv01_f32_$b.json" > "$R/precision_loop_dv01_f32_$b.txt" 2>&1
    done
  else
    for p in f64 f32; do cp "$O/${m}_${p}_timing_1/"* "$O/${m}_${p}_shipped/"; done
    python3 "$PC" $m "$O/${m}_f64_shipped" "$O/${m}_f32_shipped" --json "$R/precision_loop_${m}_f32.json" > "$R/precision_loop_${m}_f32.txt" 2>&1
  fi
  # PTX float64 counts: after (defaults) and before (5a and 5b off)
  j gpu-ptx-f64 $m f32 > "$R/ptx-f64_${m}_f32_after.json"
  rm -rf "$ALT/before/$m"; mkdir -p "$ALT/before/$m"
  PILOT_BUILD_DIR="$ALT/before" PILOT_RED_F64=1 PILOT_ROUND_F64=1 PILOT_DATA="$B/$m/data" j loop-build $m f32 > /dev/null
  PILOT_BUILD_DIR="$ALT/before" PILOT_DATA="$B/$m/data" j gpu-ptx-f64 $m f32 > "$R/ptx-f64_${m}_f32_before.json"
  # 5a off (5b on): the GPU form's precision against the same f64 GPU-order outputs
  rm -rf "$ALT/red64/$m"; mkdir -p "$ALT/red64/$m"; ln -s "$B/$m/f64" "$ALT/red64/$m/f64"
  PILOT_BUILD_DIR="$ALT/red64" PILOT_RED_F64=1 PILOT_DATA="$B/$m/data" j loop-build $m f32 > /dev/null
  PILOT_BUILD_DIR="$ALT/red64" PILOT_DATA="$B/$m/data" j gpu-check-cpu $m f32 > "$R/gpu-check-cpu_${m}_f32_5a_off.json"
  PILOT_BUILD_DIR="$ALT/red64" PILOT_DATA="$B/$m/data" j gpu-ptx-f64 $m f32 > "$R/ptx-f64_${m}_f32_5a_off.json"
done
# dv01_25bp (optional): f64 loop and GPU form
rm -rf "$B/dv01_25bp/f64"
j loop-build dv01_25bp f64 > "$R/loop-build_dv01_25bp_f64.json"
j loop-run dv01_25bp shipped 1 f64 "$O/d25_shipped" > "$R/loop-run_dv01_25bp_shipped_1_f64.json"
j loop-run dv01_25bp twins1050 4 f64 "$O/d25_twins" > "$R/loop-run_dv01_25bp_twins1050_4_f64.json"
{ checker dv01_25bp shipped "$O/d25_shipped"; checker dv01_25bp twins1050 "$O/d25_twins"; } > "$R/check_loop_dv01_25bp_f64.txt" 2>&1
j gpu-check-cpu dv01_25bp f64 > "$R/gpu-check-cpu_dv01_25bp_f64.json"
echo done
