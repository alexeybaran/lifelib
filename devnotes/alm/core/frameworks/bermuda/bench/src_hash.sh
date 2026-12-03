#!/usr/bin/env bash
# The hash naming FW-1's builds: every source a W1 / small build reads, by content -- the
# core's almcore and model packages, its W1 builder, the framework modules whose code is built
# into the model (assumptions, model, compile; the data) and the build scripts.  Modules the
# built model only imports at run time (solve.py, run.py) and the other bench scripts are not
# build inputs: changing them does not make a build stale.
# usage: bash bench/src_hash.sh    -> 12 hex digits
set -euo pipefail
CORE=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$CORE"
F=frameworks/bermuda
{ find almcore model \( -name __pycache__ \) -prune -o \
    -type f \( -name '*.py' -o -name '*.pyx' -o -name '*.pxd' -o -name '*.csv' -o -name '*.json' \) -print
  find $F/data -type f
  printf '%s\n' $F/__init__.py $F/assumptions.py $F/model.py $F/compile.py $F/bench_util.py \
    $F/bench/w1_fw1.py $F/bench/small.py bench/w1_build.py almcore_path.py; } \
  | LC_ALL=C sort | xargs sha256sum | sha256sum | cut -c1-12
