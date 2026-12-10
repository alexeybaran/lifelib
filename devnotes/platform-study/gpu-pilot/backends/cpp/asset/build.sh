#!/usr/bin/env bash
# Build and run the asset step (C++17, standard library only), check it with the pilot's checker.
#   ./build.sh [INPUTS] [OUT]     default INPUTS: round2/pilot-inputs; OUT: ./out
# FMA contraction at GCC's default (-ffp-contract=fast); PILOT_ASSET_CONTRACT=off builds with -ffp-contract=off.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IN="${1:-$HERE/../../../../round2/pilot-inputs}"; OUT="${2:-$HERE/out}"
FLAGS="-std=gnu++17 -O3 -march=native -fno-fast-math"
[ "${PILOT_ASSET_CONTRACT:-}" = off ] && FLAGS="$FLAGS -ffp-contract=off"
g++ $FLAGS -o "$HERE/asset_step" "$HERE/asset_step.cpp"
"$HERE/asset_step" "$IN" "$OUT"
python3 "$IN/check_outputs.py" asset "$OUT" "$IN"
