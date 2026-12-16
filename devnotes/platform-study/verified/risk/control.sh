#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
cd "$here/../../gpu-pilot"
python models/dv01/make_inputs.py
cd backends
mkdir -p "$here/build"
out=$(mktemp -d "$here/build/control.XXXXXX")
python reference/interp.py schedule/dv01.json --book shipped --out "$out"
python reference/dv01_expected/check_outputs.py shipped "$out" ../../round2/pilot-inputs
python "$here/bridge.py" "$out"
