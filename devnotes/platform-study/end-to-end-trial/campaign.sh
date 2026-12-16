#!/usr/bin/env bash
# Execution order is serialized even on a many-core box.
set -euo pipefail
out=$1
affinity=${POC4_CORES:-$(python -c 'import os;print(",".join(map(str,sorted(os.sched_getaffinity(0))[:4])))')}
failure=0
trial(){
    local label=$1
    shift
    echo "$(date -u) $label" >&2
    taskset -c "$affinity" python benchmark.py "$@" > "$out/timing-$label.jsonl" || failure=1
}
trial py --keys amount2-2 --routes py matched --rounds 20
trial originals --keys base-2 myga-base ulsg-base --routes cpp py dotnet
trial transfer --keys myga-transfer --routes py
if [[ ${POC4_PROTOCOL:-full} == recorded ]]; then
    for route in cs jl; do
        trial "$route" --keys amount2-2 --routes "$route" matched --rounds 1
    done
    trial scale --n 100000 --keys base-2 myga-base ulsg-base --routes cpp py dotnet --workers 4 --rounds 1
    trial cs-base --keys base-2 myga-base ulsg-base --routes cs --rounds 1
    trial cs-transfer --keys myga-transfer --routes cs --rounds 1
    trial jl-base --keys base-2 myga-base ulsg-base --routes julia jl --rounds 1
    trial jl-transfer --keys myga-transfer --routes jl --rounds 1
    trial cs-recheck --keys base-2 myga-base --routes cs --rounds 1
    exit "$failure"
fi
for route in cs jl; do
    trial "$route" --keys amount2-2 --routes "$route" matched --rounds "${PAIRS:-20}"
    trial "$route-base" --keys base-2 myga-base ulsg-base --routes "$route" --rounds "${ROTATIONS:-5}"
    trial "$route-transfer" --keys myga-transfer --routes "$route" --rounds "${ROTATIONS:-5}"
    trial "$route-recursive" --keys base-2 myga-base ulsg-base --routes "$route" --mode recursive --rounds "${ROTATIONS:-5}"
done
trial julia --keys base-2 myga-base ulsg-base --routes julia --rounds "${ROTATIONS:-5}"
trial scale --n 100000 --keys base-2 myga-base ulsg-base --routes cpp dotnet julia py cs jl --rounds "${ROTATIONS:-5}"
exit "$failure"
