#!/usr/bin/env bash
# The hash naming FW-1's builds: every source a W1 / small build reads (the core's almcore and
# model packages, the core's W1 builder, the framework's code and data), by content.
# usage: bash bench/src_hash.sh    -> 12 hex digits
set -euo pipefail
CORE=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$CORE"
{ find almcore model frameworks/bermuda \
    \( -name results -o -name repro -o -name __pycache__ \) -prune -o \
    -type f \( -name '*.py' -o -name '*.pyx' -o -name '*.pxd' -o -name '*.csv' -o -name '*.json' \) -print
  echo bench/w1_build.py; echo almcore_path.py; } | LC_ALL=C sort | xargs sha256sum | sha256sum | cut -c1-12
