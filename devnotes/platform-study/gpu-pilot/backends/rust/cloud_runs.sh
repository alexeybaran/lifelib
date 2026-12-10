#!/usr/bin/env bash
# The cloud runs behind REPORT.md (no GPU): every loop-build / loop-run, gpu-build, gpu-check-cpu, the checkers and
# the precision tests. Writes results-cloud/*.json (the commands' JSON) and results-cloud/*.txt (checker output).
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="$HERE/results-cloud"; mkdir -p "$R"
O="$HERE/build/out"
MODELS="${MODELS:-myga ulsg va dv01_25bp}"
for m in $MODELS; do
  if [ "${m%%_*}" = dv01 ]; then
    CK=$(python3 -c "import json,os;s=json.load(open('$HERE/../schedule/$m.json'));print(os.path.normpath(os.path.join('$HERE/../schedule',s['check']['script'])))")
    CI=$(python3 -c "import json,os;s=json.load(open('$HERE/../schedule/$m.json'));print(os.path.normpath(os.path.join('$HERE/../schedule',s['check']['inputs_dir'])))")
    for p in f64 f32 mixed; do
      "$HERE/run.sh" loop-build $m $p > "$R/loop-build-$m-$p.json"
      for b in shipped twins1050; do
        for w in 1 4; do
          "$HERE/run.sh" loop-run $m $b $w $p "$O/loop/$m/$p/$b-w$w" > "$R/loop-run-$m-$b-w$w-$p.json"
          python3 "$CK" $b "$O/loop/$m/$p/$b-w$w" "$CI" > "$R/check-loop-$m-$b-w$w-$p.txt" 2>&1
        done
        if [ $p != f64 ]; then
          python3 "$HERE/../precision/precision_check.py" $m "$O/loop/$m/f64/$b-w1" "$O/loop/$m/$p/$b-w1" > "$R/precision-loop-$m-$b-$p.txt" 2>&1
        fi
      done
    done
    for p in f64 f32 mixed; do
      "$HERE/run.sh" gpu-build $m $p > "$R/gpu-build-$m-$p.json"
      "$HERE/run.sh" gpu-check-cpu $m $p > "$R/gpu-check-cpu-$m-$p.json"
    done
    continue
  fi
  IN=$(python3 -c "import json,os;s=json.load(open('$HERE/../schedule/$m.json'));print(os.path.normpath(os.path.join('$HERE/../schedule',s['inputs']['dir'])))")
  CK=$(python3 -c "import json;print(json.load(open('$HERE/../schedule/$m.json'))['check']['script'])")
  for p in f64 f32 mixed; do
    "$HERE/run.sh" loop-build $m $p > "$R/loop-build-$m-$p.json"
    for b in shipped timing; do
      for w in 1 4; do
        "$HERE/run.sh" loop-run $m $b $w $p "$O/loop/$m/$p/w$w" > "$R/loop-run-$m-$b-w$w-$p.json"
      done
    done
    for w in 1 4; do
      python3 "$IN/$CK" shipped "$O/loop/$m/$p/w$w" "$IN" > "$R/check-loop-$m-shipped-w$w-$p.txt" 2>&1
      python3 "$IN/$CK" timing "$O/loop/$m/$p/w$w" "$IN" > "$R/check-loop-$m-timing-w$w-$p.txt" 2>&1
    done
    if [ $p != f64 ]; then
      python3 "$HERE/../precision/precision_check.py" $m "$O/loop/$m/f64/w1" "$O/loop/$m/$p/w1" > "$R/precision-loop-$m-$p.txt" 2>&1
    fi
  done
  for p in f64 f32 mixed; do
    "$HERE/run.sh" gpu-build $m $p > "$R/gpu-build-$m-$p.json"
    "$HERE/run.sh" gpu-check-cpu $m $p > "$R/gpu-check-cpu-$m-$p.json"
  done
done
"$HERE/run.sh" gpu-routes > "$R/gpu-routes.json"
