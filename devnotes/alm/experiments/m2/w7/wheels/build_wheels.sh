#!/bin/sh
# Build the kernel wheels almcore and nkern for one interpreter.
# usage: sh build_wheels.sh PYTHON OUT [VARIANT]
#   PYTHON  /root/.venv-alm/bin/python (3.13) or /root/.venv-alm-ft/bin/python (3.14t)
#   OUT     e.g. /root/alm_build/m2/w7/wheels/cp313 ; wheels land in OUT/dist
#   VARIANT plainblas | sig | layout | nofree (nkern only; almcore is taken from OUT/dist)
# Run under /home/user/alm_build/quiet-run (C compiles).  Times each step into OUT/build_times.txt.
set -e
PY=$1; OUT=$2; VAR=$3
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT/dist"
if [ -z "$VAR" ]; then
  STAGE=$OUT/stage
  rm -rf "$STAGE"
  $PY "$HERE/stage.py" "$STAGE"
  a=$(date +%s.%N)
  (cd "$STAGE/almcore" && $PY setup.py -q bdist_wheel -d "$OUT/dist" > "$OUT/almcore_build.log" 2>&1)
  b=$(date +%s.%N)
  echo "almcore $(echo "$b - $a" | bc)" >> "$OUT/build_times.txt"
else
  STAGE=$OUT/stage_$VAR
  rm -rf "$STAGE"
  $PY "$HERE/stage.py" "$STAGE" --variant "$VAR"
fi
# nkern cimports almcore.marketlib.context: compile against the almcore wheel's .pxd, unpacked
# into a target directory (no install into the interpreter's environment)
T=$OUT/almcore_target
rm -rf "$T"
uv pip install -q --python "$PY" --no-deps --no-index --target "$T" "$OUT"/dist/almcore-*.whl
if [ -z "$VAR" ]; then
  a=$(date +%s.%N)
  (cd "$STAGE/k17" && PYTHONPATH="$T" $PY setup.py -q bdist_wheel -d "$OUT/dist" > "$OUT/k17_build.log" 2>&1)
  b=$(date +%s.%N)
  echo "k17 $(echo "$b - $a" | bc)" >> "$OUT/build_times.txt"
fi
a=$(date +%s.%N)
(cd "$STAGE/nkern" && PYTHONPATH="$T" $PY setup.py -q bdist_wheel -d "$OUT/dist${VAR:+_$VAR}" > "$OUT/nkern${VAR:+_$VAR}_build.log" 2>&1)
b=$(date +%s.%N)
echo "nkern${VAR:+_$VAR} $(echo "$b - $a" | bc)" >> "$OUT/build_times.txt"
ls -la "$OUT/dist${VAR:+_$VAR}"
