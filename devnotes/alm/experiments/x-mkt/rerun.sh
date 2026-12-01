#!/bin/bash
# X-MKT headline numbers (about 8 minutes once the builds exist).
#
# Builds (outside the repository, made if missing):
#   ~/alm_build/x-mkt/ext            compiled marketlib + assetkern        (build_ext.py, ~20 s)
#   ~/alm_build/x-mkt/models/<v>     compiled dv01_sec Market variants      (model/compile_model.py,
#                                    several minutes each; only with BUILD_MODELS=1)
# Environment: PY (default ~/alm_build/x-mkt/venv313/bin/python: CPython 3.13 with editable
# modelx, modelx-cython and lifelib from the owner's branches, numpy, pandas, Cython>=3.3,
# QuantLib, openpyxl, pytest), LIFELIB_ASSETS (a clone of lifelib-dev/lifelib-assets).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
PY=${PY:-$HOME/alm_build/x-mkt/venv313/bin/python}
EXT=${EXT:-$HOME/alm_build/x-mkt/ext}
export XMKT_MODELS=${XMKT_MODELS:-$HOME/alm_build/x-mkt/models}
LIFELIB_ASSETS=${LIFELIB_ASSETS:-$HOME/alm_build/x-mkt/lifelib-assets}
OUT=${OUT:-$HOME/alm_build/x-mkt/rerun}
rm -rf "$OUT"; mkdir -p "$OUT/raw"
[ -f "$EXT/marketlib/context.py" ] || "$PY" "$HERE/build_ext.py" "$EXT" >/dev/null
if [ "${BUILD_MODELS:-0}" = 1 ]; then
  for v in scalarA scalarB context context_std; do
    PYTHONPATH=$HERE "$PY" "$HERE/model/compile_model.py" $v "$XMKT_MODELS/$v"
  done
fi
echo "== load: $(cat /proc/loadavg)"
echo "== 1. tests, uncompiled and compiled"
(cd "$HERE" && "$PY" -m pytest -q tests 2>&1 | tail -1)
(cd "$HERE" && XMKT_PATH=$EXT "$PY" -m pytest -q tests 2>&1 | tail -1)
echo "== 2. generated-C audit of the hot functions"
"$PY" "$HERE/bench/audit_c.py" "$EXT"
echo "== 3. BondPortfolio oracle (live modelx) vs assetkern on the same contexts"
cd /tmp
XMKT_PATH=$EXT "$PY" "$HERE/bench/oracle_bondportfolio.py" "$LIFELIB_ASSETS" "$OUT/bp" "$OUT/oracle_bondportfolio.json"
echo "== 4. asset kernel (compiled, 10,000 bonds; 3 fresh processes, taskset -c 0)"
for r in 1 2 3; do
  XMKT_PATH=$EXT taskset -c 0 "$PY" "$HERE/bench/bench_kernel.py" "$OUT/raw/kernel.jsonl" >/dev/null
done
echo "== 5. scenario sets (1,000 x 601 x 6 x 30)"
XMKT_PATH=$EXT taskset -c 0 "$PY" "$HERE/bench/bench_scenarios.py" "$OUT/raw/scenarios.jsonl" "$HOME/alm_build/x-mkt/sets/rerun" >/dev/null
echo "== 6. Market variants of dv01_sec (3 fresh processes each, taskset -c 0)"
for v in scalarA scalarB context context_std; do
  if [ -d "$XMKT_MODELS/$v" ]; then
    for r in 1 2 3; do
      XMKT_PATH=$EXT taskset -c 0 "$PY" "$HERE/bench/bench_market.py" compiled $v "$OUT/raw/market.jsonl" --liab >/dev/null || echo "FAILED compiled $v"
    done
  fi
done
for v in scalarB context; do
  XMKT_PATH=$EXT taskset -c 0 "$PY" "$HERE/bench/bench_market.py" export $v "$OUT/raw/market.jsonl" >/dev/null || echo "FAILED export $v"
done
echo "== load: $(cat /proc/loadavg)"
"$PY" "$HERE/bench/summarize.py" "$OUT/raw"
