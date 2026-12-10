#!/usr/bin/env bash
# Build and run the asset step (C++17, standard library only), check it with the pilot's checker.
#   ./build.sh [INPUTS] [OUT]     default INPUTS: round2/pilot-inputs; OUT: ./out
# The owner's R1 (optimal settings): -O3 -march=native, contraction at GCC's default (FMA fusion), -flto, no fast-math.
# PILOT_ASSET_CONTRACT=off builds with -ffp-contract=off (then every value is bit-equal to the reference).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IN="${1:-$HERE/../../../../round2/pilot-inputs}"; OUT="${2:-$HERE/out}"
FLAGS="-std=gnu++17 -O3 -march=native -flto=auto -fno-fast-math"
[ "${PILOT_ASSET_CONTRACT:-}" = off ] && FLAGS="$FLAGS -ffp-contract=off"
g++ $FLAGS -o "$HERE/asset_step" "$HERE/asset_step.cpp"
"$HERE/asset_step" "$IN" "$OUT"
python3 "$IN/check_outputs.py" asset "$OUT" "$IN"
