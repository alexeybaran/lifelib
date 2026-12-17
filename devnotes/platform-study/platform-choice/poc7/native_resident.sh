#!/usr/bin/env bash
# The VA resident speaks the shared JSONL protocol without a Python bridge.
# For example: printf '%s\n' '{"op":"query","value":null}' | bash native_resident.sh
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
# Stage the common loader first. Opted-in conversions use the Julia stager.
POC7_HANDOVER=0 bash "$here/../jl/stage.sh" "$tmp"
engine="$tmp/native-performance-recovery/jl"
if [[ ${POC7_HANDOVER:-0} == 1 ]]; then
    "${STUDY_JULIA:-julia}" --startup-file=no "$here/stage_native.jl" "$engine"
fi
cp "$here/../jl/resident.jl" "$here/native_resident.jl" "$engine/"
if [[ -n ${POC7_CSV_ROOT:-} ]]; then
    # Bind each edit digest to exactly the CSV snapshot this worker opened.
    POC7_CSV_ROOT=$(realpath -e "$POC7_CSV_ROOT")
    if [[ -n ${RUN:-} ]]; then
        export POC7_CSV_RECEIPT="$(realpath -m "$RUN/julia/resident/inputs.sha256")"
    fi
    grep -Fq 'sha256(source * change * string(a))' "$engine/resident.jl"
    sed -i 's/sha256(source \* change \* string(a))/sha256(source * change * string(a) * read("inputs.sha256", String))/' "$engine/resident.jl"
fi
script="$engine/replay.sh"
[[ $(grep -Fxc 'cd "$stage"' "$script") == 1 ]]
[[ $(grep -Fc -- '-O3 --startup-file=no main.jl "$@"' "$script") == 1 ]]
sed -i '
    /^cd "\$stage"$/i cp "$here/resident.jl" "$here/native_resident.jl" "$stage"
    s/-O3 --startup-file=no main.jl "\$@"/-O0 --startup-file=no native_resident.jl/
' "$script"
export POC5_JULIA_SCRATCH="$tmp/stage"
bash "$script" verify amount2-2 recursive "$tmp"
