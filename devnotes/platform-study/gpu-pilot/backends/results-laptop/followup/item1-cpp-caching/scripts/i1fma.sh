# Item 1: is s2's MYGA difference from main FMA contraction placement? Build main and s2 MYGA f64 with -ffp-contract=off
# and compare their outputs (shipped and timing).
C=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/cpp-item1
B=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends
export PILOT_CXXFLAGS_EXTRA="-ffp-contract=off"
(cd $B/cpp && PILOT_BUILD_DIR=$C/build-mainNC ./run.sh loop-build myga f64 | tail -1 | grep -o '"ok": [a-z]*')
(cd $C && PILOT_SPEED=hist PILOT_BUILD_DIR=$C/build-s2NC ./run.sh loop-build myga f64 | tail -1 | grep -o '"ok": [a-z]*')
unset PILOT_CXXFLAGS_EXTRA
for st in mainNC s2NC; do
  for b in shipped timing; do
    mkdir -p ~/c1/out/$st/$b
    (cd $C && PILOT_BUILD_DIR=$C/build-$st PILOT_DATA=~/c1/data/myga PILOT_REPS=1 ./run.sh loop-run myga $b 1 f64 ~/c1/out/$st/$b | tail -1 | grep -o '"ok": [a-z]*')
  done
done
for b in shipped timing; do
  for f in ~/c1/out/mainNC/$b/*.bin; do
    n=$(basename $f); cmp -s $f ~/c1/out/s2NC/$b/$n && echo "contract off, $b $n: main = s2" || echo "contract off, $b $n: DIFFER"
  done
done
