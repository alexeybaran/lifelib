#!/bin/bash
# Copy the kernel sources into $2 and compile them there with the interpreter $1.
set -e
SRC=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$2"; cp "$SRC"/xc_*.py "$SRC"/xc_*.pxd "$SRC"/setup_ext.py "$2"/
cd "$2" && "$1" setup_ext.py build_ext --inplace > build.log 2>&1 && ls *.so
