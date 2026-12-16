#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out=${POC5_OUT:?set POC5_OUT to a fresh scratch directory}
mkdir -p "$out"
export CS_REPORT=full CS_MODE=recursive
CS_ASSUMPTION='{"phi_glwb_curr":0.0135}' bash replay.sh query va 3 PhiGlwb '[0]' > "$out/query.jsonl"
jq -se 'map(select(.repeat==1)) | length == 2 and all(.hits == 1 and .misses == 0)' "$out/query.jsonl" >/dev/null
jq -se 'map(select(.repeat==0)) | length == 2 and all(.misses > 0) and .[0].value != .[1].value' "$out/query.jsonl" >/dev/null
bash replay.sh query va 3 Expenses '[74]' > "$out/expense-query.jsonl"
jq -se 'map(select(.repeat==1)) | length == 1 and .[0].hits == 1 and .[0].misses == 0' "$out/expense-query.jsonl" >/dev/null
