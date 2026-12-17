#!/usr/bin/env bash
# Compare the actual source artifacts from the stock and conversion builds.
# Emitted Julia report expressions are captured before macro expansion.
set -euo pipefail
root=$(realpath -e "${RUN:?set RUN to control root}")
reports=$(realpath -e "${1:-$root/csv-reports}")
sha() { sha256sum < "$1" | cut -d' ' -f1; }
emit() {
    local route=$1 mode=$2 control=$3 converted=$4
    local h f
    [[ -s $control && -s $converted ]] || { echo "Missing $control or $converted" >&2; exit 1; }
    h=$(sha "$control")
    f=$(sha "$converted")
    jq -cn --arg case "$name" --arg route "$route" --arg mode "$mode" \
      --arg stock "${control#"$root"/}" --arg candidate "${converted#"$reports"/}" \
      --arg h "$h" --arg f "$f" \
      '{case:$case,route:$route,mode:$mode,control:$stock,conversion:$candidate,
        control_sha256:$h,conversion_sha256:$f,identical:($h==$f)}'
}
for name in myga-base base-2 ulsg-base; do
    case $name in
        myga-base) model=myga; task=myga; class=Myga; variant=myga-base ;;
        base-2) model=va; task=va; class=Va; variant=base ;;
        ulsg-base) model=ulsg; task=unseen; class=Unseen; variant=ulsg-base ;;
    esac
    stock=$root/portfolio/$name
    c=$reports/native-cs/$name
    if [[ ${POC7_REPLAY:-0} == 1 ]]; then c=$reports/native-cs-pilot/$name; fi
    j=$reports/julia/$name
    emit C recursive "$stock/dotnet/recursive/controls/recursive-source/pilot/dotnet/src/Models/$class/${class}Tuned.g.cs" \
        "$c/recursive/artifacts/recursive/$variant-benchmark/Generated.cs"
    emit C cpu "$stock/dotnet/cpu/dotnet/build/$model/loop-f64/Model.g.cs" \
        "$c/cpu/artifacts/cpu/$variant-benchmark/Generated.cs"
    emit J recursive "$stock/julia/recursive/controls/recursive-source/pilot/julia/model/$task.jl" \
        "$j/recursive/verify-bench/artifacts/report.jl"
    emit J cpu "$stock/julia/cpu/julia/build/$model/model_f64.jl" \
        "$j/cpu/verify-bench/artifacts/report.jl"
done
