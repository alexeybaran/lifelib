#!/usr/bin/env bash
# Prepared toolchains. Codon may be extracted locally from the pinned toolkit.
set -euo pipefail
cd "$(dirname "$0")"
run=$(realpath "$1")
export PLAN="$run/va/lag2"
python dotnet/replay.py "$PLAN"
python controls/lag2.py "$run"
python rust/replay.py "$PLAN"
bash codon/replay.sh
