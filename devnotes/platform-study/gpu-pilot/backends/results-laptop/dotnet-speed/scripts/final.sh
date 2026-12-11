#!/usr/bin/env bash
SP=$(dirname "$(readlink -f "$0")")
G=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends
C=$G/dotnet-speed
cp $SP/finalt.py $SP/compare.py $SP/checks.py $C/
mkdir -p ~/ddiag/speed
echo "== f32 builds"
bash $SP/bld.sh b3-hist cache,hist f32 | grep -v '^$' | grep -v 'Gen speed'
cd $G/dotnet
for m in myga ulsg va dv01; do
  PILOT_BUILD_DIR=$C/b0-main ./run.sh loop-build $m f32 > /tmp/b.json 2>&1
  grep -o '"ok": [a-z]*\|"build_s": [0-9.]*' /tmp/b.json | tr '\n' ' ' | sed "s/^/b0-main(main back end) $m f32 /"; echo
done
echo "== build time, fresh build dirs, f64, 2 rounds interleaved (main back end vs best state)"
for r in 1 2; do for m in myga ulsg va dv01; do
  rm -rf $C/bt-main $C/bt-best
  (cd $G/dotnet && PILOT_BUILD_DIR=$C/bt-main ./run.sh loop-build $m f64 > /tmp/b1.json 2>&1)
  (cd $C && PILOT_HOIST=1 PILOT_SPEED=cache,hist PILOT_BUILD_DIR=$C/bt-best ./run.sh loop-build $m f64 > /tmp/b2.json 2>&1)
  echo "build $r $m main $(grep -o '"build_s": [0-9.]*' /tmp/b1.json) best $(grep -o '"build_s": [0-9.]*' /tmp/b2.json)"
  [ $r = 1 ] && { cmp -s $C/bt-main/$m/loop-f64/Model.g.cs $C/b0-main/$m/loop-f64/Model.g.cs && echo "  b0-main $m: generated code = main back end's" || echo "  b0-main $m: generated code DIFFERS from main back end's"; }
done; done
rm -rf $C/bt-main $C/bt-best
echo "== f32 precision checks (best state; identity vs main f32 as information)"
bash $SP/chk.sh b3-hist f32
echo "== final 1-worker f64 table, main vs best"
bash $SP/cmp.sh b0-main b3-hist
echo "== workers, f32, start-up"
cd $C && python3 finalt.py ~/ddiag/speed/final.json
