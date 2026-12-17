#!/usr/bin/env bash
# Separate, unscored profiles of previously validated VA CPU workers.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export RUN=$(realpath "${RUN:?set RUN to the parent benchmark workspace}")
source "$here/../runtime.sh"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
variant=${1:?expected julia or csharp}
dest=$(realpath -m "${2:?use a fresh directory for this profile}")
mkdir "$dest"
case "$variant" in
  julia)
    tree=$RUN/reuse-handover/portfolio/base-2/J/cpu/tree
    # Keep the checked worker tree immutable. Only replace the profiling harness in the copy.
    mkdir "$dest/tree"
    for dir in native-study round2 verified; do ln -s "$tree/$dir" "$dest/tree/$dir"; done
    cp -R "$tree/native-performance-recovery" "$dest/tree/"
    engine=$dest/tree/native-performance-recovery/jl
    cp "$here/profile.jl" "$engine/profile.jl"
    unset POC5_JULIA_EDIT POC5_JULIA_ASSUME P7_REUSE
    export POC5_JULIA_ARTIFACTS="$dest/artifacts" POC5_JULIA_SCRATCH="$dest/stage"
    bash "$engine/replay.sh" profile base-2 cpu 1 2300 "$dest/evidence" 20 >"$dest/output.log"
    ;;
  csharp)
    root=$RUN/prefix-handover
    tool=${DOTNET_TRACE:-$RUN/trace25/dotnet-trace}
    export DOTNET_ROOT=${DOTNET_ROOT:-$RUN/dotnet} DOTNET_gcServer=1
    export PATH="$DOTNET_ROOT:$PATH"
    unset CS_REDUCTION CS_CACHE CS_BOOK CS_EDIT DOTNET_STARTUP_HOOKS
    cp -R "$root/portfolio/base-2/C/cpu/artifacts" "$dest/"
    cd "$dest"
    timeout 100 "$tool" collect --profile dotnet-sampled-thread-time,dotnet-common \
      --output trace.nettrace --show-child-io -- dotnet \
      "$root/portfolio/cs-engine/cs/driver/bin/Trial.dll" "$root/screen/C/base-2/cpu/driver" \
      "$dest" timing base-2 cpu 2300 1 "$dest/totals.bin" >run.log 2>&1
    "$tool" report trace.nettrace topN -n 40 >top.txt
    ;;
  *) echo 'expected julia or csharp' >&2; exit 2 ;;
esac
python "$here/verify.py" --run "$RUN" "--$variant" "$dest" >"$dest/receipt.jsonl"
cat "$dest/receipt.jsonl"
