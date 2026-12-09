#!/bin/sh
# Build the W6 native kernels into /root/alm_build/m2/w6/native (and the timing build into
# native_t with W6_TIMING=1).  usage: sh build_native.sh [timing]
set -e
SRC=$(cd "$(dirname "$0")/../../../m2/native" && pwd)
D=/root/alm_build/m2/w6/native
if [ "$1" = timing ]; then D=/root/alm_build/m2/w6/native_t; export W6_TIMING=1; fi
rm -rf $D; cp -r $SRC $D
cd $D && ALMCORE_PKG=/root/alm_build/core1/pkg /root/.venv-alm/bin/python setup_w6.py build_ext --inplace -q
echo built $D
