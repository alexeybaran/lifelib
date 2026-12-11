F=<scripts-dir>
B=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends
R=$B/rust-item2
grep -c '^import os\|^import json, os\|import.* os' $R/gen.py
cd $R
for spec in ${@:-"s0:myga:f32" "hs:myga:f32"}; do
  IFS=: read st m p <<< "$spec"
  hsv=""; [ $st = hs ] && hsv=1
  r=$(RB_HIST_SCALARS=$hsv PILOT_BUILD_DIR=$HOME/c2/rb-$st ./run.sh gpu-build $m $p 2>&1 | tail -1)
  echo "$st $m $p: $(echo "$r" | grep -o '"ok": [a-z]*\|"build_s": [0-9.]*\|"error": "[^"]*' | tr '\n' ' ' | cut -c1-600)"
done
for spec in ${@:-"s0:myga:f32" "hs:myga:f32"}; do
  IFS=: read st m p <<< "$spec"
  if [ $st = s0 ]; then cmp -s ~/c2/rb-s0/$m/$p/model.rs $B/rust/build/$m/$p/model.rs && echo "s0 $m $p model.rs = main's" || echo "s0 $m $p model.rs DIFFERS"; fi
  [ $st = hs ] && echo "hs $m $p: $(grep -c 'st.sh0_' ~/c2/rb-hs/$m/$p/model.rs) sh0 uses"
done
