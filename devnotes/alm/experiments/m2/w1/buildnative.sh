#!/bin/sh
# Copy m2/native to the W1 build folder and compile it in place.
set -e
SRC=$(cd "$(dirname "$0")/../../../m2/native" && pwd)
DST=${ALM_NATIVE:-/root/alm_build/m2/w1/native}
mkdir -p "$DST"
cp -r "$SRC"/. "$DST"/
cd "$DST"
ALMCORE_PKG=/root/alm_build/core1/pkg /root/.venv-alm/bin/python setup.py build_ext --inplace -q 2>&1 | grep -E "error|Error|^nkern/kreal" | head -40 || true
ls -la nkern/kreal*.so
