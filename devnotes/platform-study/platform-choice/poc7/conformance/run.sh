#!/usr/bin/env bash
set -euo pipefail
here=$(realpath "$(dirname "$0")")
engine=$(realpath "$here/../../../native-performance-recovery")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export POC7_HANDOVER=1 POC7_REPLAY=1 POC7_COMPACT=1 POC7_WIDE=1 POC7_TURBO=1 POC7_PILOT_SPACE=1
export POC7_REPORT_MODE=cpu POC7_VA22=1 POC7_FLUSH=1 POC7_INTERIOR=1 POC7_DENSE=1 POC7_RANGE=1
unset POC7_FULL_MEMO POC7_CSV_ROOT POC7_CS_BENCHMARK
case ${1:-all} in
    P|C|J|all) ;;
    *) echo "Expected P, C, J or all" >&2; exit 64 ;;
esac
if [[ ${1:-all} == P || ${1:-all} == all ]]; then python "$here/check.py"; fi
if [[ ${1:-all} == C || ${1:-all} == all ]]; then
    export CS_HANDOVER=1 CS_SCHEDULE=compact CS_WIDE=1 CS_PILOT_REPLAY=1
    mkdir "$work/cs"
    cp "$engine/cs/"*.cs "$engine/cs/Trial.csproj" "$engine/../native-study/cs/InputBook.cs" "$work/cs/"
    cp "$here/Check.cs" "$work/cs/Program.cs"
    bash "$here/../stage_native_cs.sh" "$work/cs"
    (cd "$work/cs" && dotnet build -c Release --disable-build-servers -v:q >build.log || { cat build.log >&2; exit 1; })
    dotnet "$work/cs/bin/Release/net10.0/Trial.dll" "$here/cases.tsv"
fi
if [[ ${1:-all} == J || ${1:-all} == all ]]; then
    bash "$here/../../jl/stage.sh" "$work/tree"
    (cd "$work/tree/native-performance-recovery/jl" && julia --startup-file=no -O0 "$here/check.jl")
fi
