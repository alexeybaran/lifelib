#!/bin/bash
# the 8bd26eb rerun (BACKEND-TASK after the precision study, item 6); results in $R
cd /home/user/alexeybaran/lifelib-gpu/devnotes/platform-study/gpu-pilot/backends/dotnet
B=$PWD/..; R=/tmp/claude-0/s/529584997043/scratchpad/g/m8; mkdir -p $R/{gcc,loop,dv01,prec,time}
export DOTNET_ROOT=$PWD/.toolchain/dotnet PATH=$PWD/.toolchain/dotnet:$PATH
log() { echo "[$(date +%T)] $*" | tee -a $R/log.txt; }
# the schedule's checker: chk MODEL KIND DIR
chk() { python3 - "$B/schedule/$1.json" "$2" "$3" <<'PY'
import json,os,subprocess,sys
s=json.load(open(sys.argv[1])); c=s["check"]; d=os.path.dirname(sys.argv[1])
script=os.path.normpath(os.path.join(d,c["script"]) if "inputs_dir" in c else os.path.join(d,s["inputs"]["dir"],c["script"]))
extra=os.path.normpath(os.path.join(d,c.get("inputs_dir") or s["inputs"]["dir"]))
r=subprocess.run(["python3",script,sys.argv[2],sys.argv[3],extra],capture_output=True,text=True)
print(r.stdout+r.stderr); print("EXIT",r.returncode)
PY
}
clean() { for m in myga ulsg va dv01 dv01_25bp; do rm -rf build/$m/loop-$1 build/$m/gpu-$1 build/$m/gpu-$1-software; done; }
lv() { grep -q '"levels"' $B/schedule/$1.json; }
f32set() {  # f32set TAG: gpu-check-cpu f32 (precision test) and the DV01 extras, for the current switches
  local T=$1
  for m in myga ulsg va dv01 dv01_25bp; do
    log "gcc $m f32 $T"; ./run.sh gpu-check-cpu $m f32 > $R/gcc/$m-f32-$T.json 2>&1
    cp build/$m/gpu-f32/check/precision_f32.txt $R/prec/gcc-$m-f32-$T.txt 2>/dev/null
    if lv $m; then
      PILOT_GPU_DEVICE=cpu ./run.sh gpu-run $m twins1050 f32 $R/dv01/gpu-$m-f32-$T-twins1050 > $R/dv01/gpu-$m-f32-$T-twins1050.json 2>&1
      python3 $B/precision/precision_check.py $m $R/dv01/gpu-$m-f64-twins1050 $R/dv01/gpu-$m-f32-$T-twins1050 > $R/prec/gpu-$m-f32-$T-twins1050.txt 2>&1
      for b in shipped twins1050; do
        ./run.sh loop-run $m $b 4 f32 $R/loop/$m-f32-$T-$b > $R/loop/$m-f32-$T-$b.json 2>&1
        python3 $B/precision/precision_check.py $m $R/loop/$m-f64-$b $R/loop/$m-f32-$T-$b > $R/prec/loop-$m-f32-$T-$b.txt 2>&1
      done
    fi
  done
}
log start; clean f64; clean f32
# f64: GPU form on the CPU (accelerator + emulation + checkers) and the loop form's checkers
for m in myga ulsg va dv01 dv01_25bp; do
  log "gcc $m f64"; ./run.sh gpu-check-cpu $m f64 > $R/gcc/$m-f64.json 2>&1
  if lv $m; then books="shipped twins1050"; else books="shipped timing"; fi
  for b in $books; do
    ./run.sh loop-run $m $b 4 f64 $R/loop/$m-f64-$b > $R/loop/$m-f64-$b.json 2>&1
    chk $m $b $R/loop/$m-f64-$b > $R/loop/$m-f64-$b.check.txt 2>&1
  done
  if lv $m; then
    PILOT_GPU_DEVICE=cpu ./run.sh gpu-run $m twins1050 f64 $R/dv01/gpu-$m-f64-twins1050 > $R/dv01/gpu-$m-f64-twins1050.json 2>&1
    chk $m twins1050 $R/dv01/gpu-$m-f64-twins1050 > $R/dv01/gpu-$m-f64-twins1050.check.txt 2>&1
    chk $m shipped build/$m/gpu-f64/check/acc > $R/dv01/gpu-$m-f64-shipped.check.txt 2>&1
  fi
done
# f32 with 5a off (PILOT_RED64=1), then the default (5a on)
log "f32 default"; clean f32; f32set default
# loop times: f64 and f32, 1 and 4 workers (timing book; DV01 twins1050); nothing else runs
log "times"
for m in myga ulsg va dv01; do
  if lv $m; then b=twins1050; else b=timing; fi
  for p in f64 f32; do for w in 1 4; do
    ./run.sh loop-run $m $b $w $p $R/time/$m-$p-$b-${w}w > $R/time/$m-$p-$b-${w}w.json 2>&1
  done; done
done
log done
