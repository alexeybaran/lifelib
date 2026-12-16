#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
here=$PWD
repo=$(git rev-parse --show-toplevel)
work=$(mktemp -d)
echo "Work and fresh evidence under $work"
export OPENBLAS_NUM_THREADS=1 PYTHONOPTIMIZE=0
unset POC_BOOK POC_EDITS
(cd ../round2/va-inputs && sha256sum --quiet -c "$here/fixtures.sha256")
(cd "$repo" && bash devnotes/platform-study/next/replay.sh audit &&
 bash devnotes/platform-study/next/replay.sh core &&
 python "$here/baseline_probe.py") >"$work/controls.log"
source ../next/env.sh
mkdir -p "$HOME"
python fixtures.py "$work"
python py/check.py >"$work/py-negative.json"
python cs/route.py "$work/contracts" --contracts >"$work/contracts.log"
for r in py cs jl; do
    python native.py "$work" "$r" >"$work/$r.log" 2>&1
    python worker.py "$work" "$r"
done
python mutations.py "$work" >"$work/faults.log"
python collect.py "$work" "$work/public"
for edit in h1 h2; do
    python challenge.py "$work" "$edit" "$work/result-$edit" >"$work/$edit.log" 2>&1
done
python batch.py "$work" >"$work/batch.jsonl"
