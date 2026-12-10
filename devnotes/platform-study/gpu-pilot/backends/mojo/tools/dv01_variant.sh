#!/usr/bin/env bash
# Build and run one DV01 loop variant: tools/dv01_variant.sh PREC OUT_DIR [DOUBLE_SET]   (DOUBLE_SET: a,b,c)
# Runs the shipped and twins1050 books (1 worker) into OUT_DIR/{shipped,twins}; prints the RESULT lines.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PREC=$1; OUT=$2; DBL=${3:-}
D="$OUT/build"; mkdir -p "$D" "$OUT/shipped" "$OUT/twins"
PY="$HERE/.toolchain/venv/bin/python"
if [ -n "$DBL" ]; then "$PY" "$HERE/gen.py" "$HERE/../schedule/dv01.json" "$PREC" "$D" --double "$DBL"
else "$PY" "$HERE/gen.py" "$HERE/../schedule/dv01.json" "$PREC" "$D"; fi
"$PY" -c "import sys; sys.path.insert(0, '$HERE'); import adapter; adapter.pack(adapter.sched('dv01'), '$D')"
"$HERE/.toolchain/venv/bin/mojo" build -O3 --fp-mode contract=off --disable-warnings -DPOW_LIBM -I "$HERE/rt" -I "$HERE/drv" -I "$D" "$HERE/drv/dv01_loop.mojo" -o "$D/loop"
"$D/loop" "$D" 14 14 1 1 "$OUT/shipped"
[ -n "${ONLY_SHIPPED:-}" ] || "$D/loop" "$D" 1050 7 1 1 "$OUT/twins"
