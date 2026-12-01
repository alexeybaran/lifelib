#!/bin/bash
# build_xcost.sh PYTHON EXTDIR OUTDIR: export the probe model and compile it with mx2cy.
set -e
SRC=$(cd "$(dirname "$0")" && pwd)
PY=$1; EXT=$(cd "$2" && pwd); OUT=$3
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
rm -rf "$OUT/xcost_nomx" "$OUT/xcost_nomx_cy"* "$OUT/build"
cd "$OUT"
PYTHONPATH="$EXT:$SRC" "$PY" "$SRC/xcost_model.py" "$OUT"
cp "$SRC/sample_xcost.py" sample.py; cp "$SRC/spec_xcost.py" spec.py
PYTHONPATH="$EXT" "$(dirname "$PY")/mx2cy" xcost_nomx --sample sample.py --spec spec.py > mx2cy.log 2>&1
ls xcost_nomx_cy
