#!/bin/sh
# Copy m2/native to a W0 build folder and compile it in place.
# usage: buildnative.sh [O0|O3]   (O0: clang -O0, the fast prototyping build, in native_O0;
#                                  O3: the optimised build used for timings, in native)
set -e
SRC=$(cd "$(dirname "$0")/../../../m2/native" && pwd)
OPT=${1:-O3}
if [ "$OPT" = O0 ]; then DST=${ALM_NATIVE:-/root/alm_build/m2/w0/native_O0}; export CC='clang -pthread'
else DST=${ALM_NATIVE:-/root/alm_build/m2/w0/native}; fi
mkdir -p "$DST"
cp -r "$SRC"/. "$DST"/
cd "$DST"
NKERN_OPT=-$OPT ALMCORE_PKG=/root/alm_build/core1/pkg /root/.venv-alm/bin/python setup.py build_ext --inplace -q 2>&1 | grep -E "error|Error|^nkern/k" | head -40 || true
ls -la nkern/kreal*.so
