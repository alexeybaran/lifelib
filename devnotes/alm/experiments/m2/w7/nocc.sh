#!/bin/sh
# Run the clean venv's python with NO C compiler reachable: an empty environment, PATH holding
# only the venv's bin directory, CC/CXX pointing at nothing.  W6_BUILD and W7_* pass through.
# usage: sh nocc.sh VENV args...
V=$1; shift
exec env -i HOME=/root PATH="$V/bin" CC=/nonexistent/cc CXX=/nonexistent/c++ LANG=C.UTF-8 \
  W7_OUT=/root/alm_build/m2/w7 ${W6_BUILD:+W6_BUILD=$W6_BUILD} ${W7_TIE:+W7_TIE=$W7_TIE} ${LD_LIBRARY_PATH:+LD_LIBRARY_PATH=$LD_LIBRARY_PATH} ${W7_TIMEFILE:+W7_TIMEFILE=$W7_TIMEFILE} ${W7_MODE:+W7_MODE=$W7_MODE} ${OPENBLAS_NUM_THREADS:+OPENBLAS_NUM_THREADS=$OPENBLAS_NUM_THREADS} \
  ${W7_SHIM:+W7_SHIM=$W7_SHIM} ${PYTHON_GIL:+PYTHON_GIL=$PYTHON_GIL} ${W7_THREADS:+W7_THREADS=$W7_THREADS} \
  "$V/bin/python" "$@"
