#!/usr/bin/env bash
# Run from a full checkout. Use a fresh scratch directory outside the repository.
set -euo pipefail
: "${KIT:?Path to modelx-benchmark-toolkit checkout}"
: "${GOLD:?PoC 6 reference directory containing myga-transfer.npz}"
export KIT="$(realpath "$KIT")" GOLD="$(realpath "$GOLD")"
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
root=$(mktemp -d)
export JULIA_DEPOT_PATH="${JULIA_DEPOT_PATH:-$root/depot:}"
echo "Scratch directory $root"
python control.py "$root"
python stage.py "$root"
python bench.py "$root" "$GOLD" --pairs "${PAIRS:-2}"
python audit.py "$root" "$GOLD"
python edits.py "$root" "$GOLD"
python report.py "$root/pairs.jsonl"
