#!/usr/bin/env bash
# Quick gate of the speed round, per model touched: rebuild f64 and f32 into build/ (the shipped settings), f64
# checkers on the shipped book (and the timing / twins1050 book), f32 precision test on the shipped book. One line per
# check into results/cloud/speed/gate_<tag>.txt; exit 1 when a check fails.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TAG=${1:?tag}; MODELS="${2:-myga ulsg va dv01}"
R="$HERE/results/cloud/speed"; O="$HERE/build/cloud_out/speed_$TAG"; PC="$HERE/../precision/precision_check.py"
R2="$HERE/../../../round2"; DVC="$HERE/../reference/dv01_expected/check_outputs.py"
mkdir -p "$R" "$O"; G="$R/gate_$TAG.txt"; : > "$G"; fail=0
j() { "$HERE/run.sh" "$@" 2>>"$R/stderr.log" | tail -n 1; }
rec() { local what=$1; shift; local out; out=$("$@" 2>&1); local rc=$?
        echo "$what: rc=$rc | $(echo "$out" | tail -n 1)" >> "$G"; [ $rc -eq 0 ] || fail=1; }
for m in $MODELS; do
  for p in f64 f32; do
    rm -rf "$HERE/build/$m/$p"
    j loop-build $m $p > /dev/null
    if [ $m = dv01 ]; then
      j loop-run $m shipped 1 $p "$O/${m}_${p}" > /dev/null
      j loop-run $m twins1050 1 $p "$O/${m}_${p}_t1" > /dev/null
    else
      j loop-run $m shipped 1 $p "$O/${m}_${p}" > /dev/null
      j loop-run $m timing 1 $p "$O/${m}_${p}_t1" > /dev/null
      cp "$O/${m}_${p}_t1/"* "$O/${m}_${p}/"
    fi
  done
  if [ $m = dv01 ]; then
    rec "check $m f64 shipped" python3 "$DVC" shipped "$O/${m}_f64" "$R2/pilot-inputs"
    rec "check $m f64 twins1050" python3 "$DVC" twins1050 "$O/${m}_f64_t1" "$R2/pilot-inputs"
  else
    i=$m; [ $m = ulsg ] && i=unseen
    rec "check $m f64 shipped" python3 "$R2/$i-inputs/check_$i.py" shipped "$O/${m}_f64" "$R2/$i-inputs"
    rec "check $m f64 timing" python3 "$R2/$i-inputs/check_$i.py" timing "$O/${m}_f64_t1" "$R2/$i-inputs"
  fi
  rec "precision $m f32 shipped" python3 "$PC" $m "$O/${m}_f64" "$O/${m}_f32"
done
cat "$G"; exit $fail
