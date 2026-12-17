#!/usr/bin/env bash
# Keep the original loader and audit. Qualify Base.keys in a disposable copy.
set -euo pipefail
src=$(realpath "$(dirname "$0")/../../native-performance-recovery/jl")
root=$1
mkdir -p "$root/native-performance-recovery"
cp -r "$src" "$root/native-performance-recovery/jl"
for d in native-study round2 verified; do ln -s "$src/../../$d" "$root/$d"; done
file=$root/native-performance-recovery/jl/main.jl
if [[ -n ${POC7_CSV_ROOT:-} ]]; then
    [[ -d $POC7_CSV_ROOT && -s $(dirname "$file")/csvbook.jl ]] ||
        { echo 'Missing Julia CSV reader or product directory' >&2; exit 2; }
fi
grep -Fq ', keys(m.DEFINITIONS)' "$file"
sed -i 's/, keys(m.DEFINITIONS)/, Base.keys(m.DEFINITIONS)/' "$file"
# Include the identity transform itself in the hash of main.jl.
grep -Fq 'native = sprint(show, Base.remove_linenums!(deepcopy(code)))' "$file"
sed -i 's/native = sprint(show, Base.remove_linenums!(deepcopy(code)))/native = sprint(show, portable_report(Base.remove_linenums!(deepcopy(code))))/' "$file"
sed -i "1r $(dirname "$0")/../poc7/canonical.jl" "$file"
if [[ ${POC7_HANDOVER:-0} == 1 ]]; then
    julia --startup-file=no -O0 "$(dirname "$0")/../poc7/stage_native.jl" "$(dirname "$file")"
fi
if [[ ${POC7_JL_BENCHMARK:-0} == 1 && ${POC7_REPLAY:-0} != 1 ]]; then
    [[ $(grep -oF '1:(mode == "recursive" ? 3 : 1)' "$file" | wc -l) == 1 ]]
    sed -i 's/1:(mode == "recursive" ? 3 : 1)/1:3/' "$file"
fi
