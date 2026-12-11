#!/usr/bin/env bash
# bld.sh STATE SPEED [precs]: build the four models of a state (PILOT_HOIST=1 + PILOT_SPEED), print the generator's counts
C=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet-speed
cd $C
for p in ${3:-f64}; do for m in myga ulsg va dv01; do
  PILOT_HOIST=1 PILOT_SPEED=$2 PILOT_BUILD_DIR=$C/$1 ./run.sh loop-build $m $p > /tmp/b.json 2>&1 || true
  grep -o '"ok": [a-z]*\|"error": "[^"]*\|"build_s": [0-9.]*' /tmp/b.json | tr '\n' ' ' | cut -c1-600 | sed "s/^/$1 $m $p /"; echo
  grep 'Gen speed' $C/$1/$m/loop-$p/gen.log || true
done; done
