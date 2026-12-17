#!/usr/bin/env bash
# Keep the original loader and audit. Qualify Base.keys in a disposable copy.
set -euo pipefail
src=$(realpath "$(dirname "$0")/../../native-performance-recovery/jl")
root=$1
mkdir -p "$root/native-performance-recovery"
cp -r "$src" "$root/native-performance-recovery/jl"
for d in native-study round2 verified; do ln -s "$src/../../$d" "$root/$d"; done
file=$root/native-performance-recovery/jl/main.jl
grep -Fq ', keys(m.DEFINITIONS)' "$file"
sed -i 's/, keys(m.DEFINITIONS)/, Base.keys(m.DEFINITIONS)/' "$file"
# Include the identity transform itself in the hash of main.jl.
grep -Fq 'native = sprint(show, Base.remove_linenums!(deepcopy(code)))' "$file"
sed -i 's/native = sprint(show, Base.remove_linenums!(deepcopy(code)))/native = sprint(show, portable_report(Base.remove_linenums!(deepcopy(code))))/' "$file"
sed -i "1r $(dirname "$0")/../poc7/canonical.jl" "$file"
if [[ ${POC7_HANDOVER:-0} == 1 ]]; then
    python "$(dirname "$0")/../poc7/handover.py" jl "$(dirname "$file")"
fi
