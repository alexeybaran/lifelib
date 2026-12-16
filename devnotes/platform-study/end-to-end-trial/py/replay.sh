#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export POC4_HOME="${POC4_HOME:-/workspace}"
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p "$POC4_HOME"
dest=$(mktemp -d "$POC4_HOME/py-replay.XXXXXX")
echo "Python evidence in $dest" >&2
sha256sum --check replay.lock >&2
verify() {
    python run.py >"$dest/matrix.jsonl"
    python revealed.py new1 new2 >"$dest/changes.jsonl"
    python checks.py "$dest/matrix.jsonl" "$dest/changes.jsonl" >"$dest/checks.json"
    python baseline.py "$dest/matrix.jsonl" >"$dest/baseline.json"
}
release() {
    python release.py | tee "${RELEASE:-$POC4_HOME/release.jsonl}"
}
live() {
    python live.py >"$dest/live.json"
    python sessions.py >"$dest/sessions.json"
}
types() {
    python type_probe.py >"$dest/types.jsonl"
}
isolate() {
    bash isolate.sh >"$dest/isolated.json"
}
case "${1:-all}" in
    verify|release|isolate|live|types) "$1" ;;
    all) verify; release; live; types; isolate ;;
    *) echo "usage: bash py/replay.sh {verify|release|isolate|live|types|all}" >&2; exit 2 ;;
esac
