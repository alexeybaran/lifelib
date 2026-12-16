#!/usr/bin/env bash
# Retain disassembly in scratch. Recheck each report from the loaded image.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=${RUN:?}
out=$(mktemp -d "$root/jit.XXXXXXXX")
export CS_REUSE=1 CS_MODE=cpu CS_REPORT=full DOTNET_TieredCompilation=0
export DOTNET_JitDisasm='NativeStudy.Models.Projection:*'
for case in myga-base base-2 ulsg-base; do
    name=${case%-2}
    source="$root/screen/C/$case/cpu"
    mkdir -p "$out/$case/artifacts/cpu"
    cp -r "$source/artifacts" "$out/$case/artifacts/cpu/$name"
    export DOTNET_JitStdOutFile="$out/$case/jit.txt"
    dotnet "$root/native/cs/driver/bin/Trial.dll" "$source/driver" "$out/$case" "$name" > "$out/$case/load.jsonl"
    python "$here/jit.py" "$out/$case" "$root/gold" | tee -a "$out/summary.jsonl"
done
