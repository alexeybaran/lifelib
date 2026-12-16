#!/usr/bin/env bash
# Existing published plan only. Run after the fresh-plan correctness checks.
set -euo pipefail
cd "$(dirname "$0")"
export PILOT_BUILD_DIR="$(mktemp -d "$PWD/build/published.XXXXXX")"
echo "$PILOT_BUILD_DIR"
PILOT_CXXFLAGS_EXTRA=-ffp-contract=off bash ../gpu-pilot/backends/cpp/run.sh loop-build va f64
