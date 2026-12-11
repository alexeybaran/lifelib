set -e
SP=$(dirname "$(readlink -f "$0")")
C=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet-speed
cd $C
echo "== checks b1-hoist"
../.venv/bin/python checks.py $C/b1-hoist $C/b0-main
python3 $SP/patch23.py
cp $SP/patch4.py $SP/compare.py $SP/checks.py $C/ 2>/dev/null || true
for m in myga ulsg va dv01; do
  PILOT_HOIST=1 PILOT_SPEED=cache PILOT_BUILD_DIR=$C/b2-cache ./run.sh loop-build $m f64 > /tmp/b.json 2>&1 || true
  grep -o '"ok": [a-z]*\|"error": "[^"]*' /tmp/b.json | tr '\n' ' ' | sed "s/^/b2-cache $m /"; echo
  grep 'Gen speed' $C/b2-cache/$m/loop-f64/gen.log || true
done
