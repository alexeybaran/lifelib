#!/usr/bin/env bash
# Item 1: the copy backends/cpp-item1 (tracked files of backends/cpp, its .deps linked), the patched generator, the
# builds: main (the main back end's run.sh), s0 (copy, no switch), s1 cache, s2 hist, s3 cache+hist; data-prep once.
set -e
F=<scripts-dir>
REPO=~/claude/lifelib
B=$REPO/devnotes/platform-study/gpu-pilot/backends
C=$B/cpp-item1
if [ ! -e $C ]; then
  mkdir -p $C
  (cd $REPO && git archive HEAD devnotes/platform-study/gpu-pilot/backends/cpp | tar -x -C /tmp && true)
  cp -a /tmp/devnotes/platform-study/gpu-pilot/backends/cpp/. $C/ && rm -rf /tmp/devnotes
  ln -s $B/cpp/.deps $C/.deps
  grep -q 'cpp-item1' $REPO/.git/info/exclude || echo 'devnotes/platform-study/gpu-pilot/backends/cpp-item1/' >> $REPO/.git/info/exclude
  python3 $F/cpp_patch.py $B/cpp/gen.py $C/gen.py
fi
mkdir -p ~/c1/data
MD=$REPO/lifelib/libraries/uslib/products
for m in myga ulsg va dv01; do
  [ -f ~/c1/data/$m/data.json ] || [ -d ~/c1/data/$m/dv01 ] || PILOT_MODELS=$MD $B/cpp/run.sh data-prep $m ~/c1/data/$m | tail -1 | cut -c1-200
done
ls ~/c1/data/*
for m in myga ulsg va dv01; do
  r=$(cd $B/cpp && PILOT_BUILD_DIR=$C/build-main ./run.sh loop-build $m f64 | tail -1); echo "main $m: $(echo $r | grep -o '"ok": [a-z]*\|"build_s": [0-9.]*' | tr '\n' ' ')"
  for st in "s0:" "s1:cache" "s2:hist" "s3:cache,hist"; do
    n=${st%%:*}; sp=${st#*:}
    r=$(cd $C && PILOT_SPEED=$sp PILOT_BUILD_DIR=$C/build-$n ./run.sh loop-build $m f64 | tail -1)
    echo "$n $m: $(echo $r | grep -o '"ok": [a-z]*\|"build_s": [0-9.]*\|"error": "[^"]*' | tr '\n' ' ' | cut -c1-400)"
    cat $C/build-$n/$m/f64/bin/speed.txt 2>/dev/null | grep 'gen speed' | sed 's/^/    /'
  done
  cmp -s $C/build-main/$m/f64/bin/model.h $C/build-s0/$m/f64/bin/model.h && echo "  s0 $m model.h = main's" || echo "  s0 $m model.h DIFFERS from main's"
done
