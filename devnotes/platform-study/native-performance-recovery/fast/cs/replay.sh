#!/usr/bin/env bash
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
root=$(git -C "$here" rev-parse --show-toplevel)
study=$root/devnotes/platform-study
loop=0925d0bcbf2df6463226c3f0ef8d5129e7c94c1c
prefix=devnotes/platform-study
backend=$prefix/gpu-pilot/backends
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1

usage() {
    printf '%s\n' 'replay.sh build WORK base|amount2|new1 [20|22]'
    printf '%s\n' 'replay.sh run WORK shipped|timing|N WORKERS OUT [RAW_BOOK]'
    exit 64
}

[[ $# -ge 2 ]] || usage
operation=$1
work=$(realpath -m "$2")
shift 2
export DOTNET_CLI_HOME="$work/home"
unset PILOT_PIN PILOT_SPEED PILOT_HOIST PILOT_RED64 PILOT_ROUND64

case "$operation" in
build)
    [[ $# -ge 1 && $# -le 2 ]] || usage
    revision=$1
    columns=${2:-22}
    [[ $revision == base || $revision == amount2 || $revision == new1 ]] || usage
    [[ $columns == 20 || $columns == 22 ]] || usage
    mkdir "$work"
    mkdir "$work"/{pinned,author,bridge,worker,logs,home}
    git -C "$root" archive "$loop" "$backend"/dotnet/{src,data,gen} "$backend/schedule/va.json" "$prefix/round2/va-inputs/data.json" "$prefix/round2/va-inputs/refs.json" |
        tar -x -C "$work/pinned"
    dotnet_dir=$work/pinned/$backend/dotnet
    cp "$work/pinned/$backend/schedule/va.json" "$work/va.base.json"
    if [[ $columns == 22 ]]; then
        jq '.month.cells as $cells |
            .quantities += ([ "lapse_wd_factor", "bonus_pp" ] | to_entries |
                map(.key as $index | .value as $name |
                    {name:$name, cell:$name, index:(20+$index), delay:($cells[]|select(.name==$name)|.delay)}))'             "$work/va.base.json" > "$work/plan.json"
    else
        cp "$work/va.base.json" "$work/plan.json"
    fi
    cp "$here"/Bridge.{cs,csproj} "$work/bridge/"
    cp "$work/pinned/$prefix/round2/va-inputs/data.json" "$work/raw-data.json"
    cp "$work/pinned/$prefix/round2/va-inputs/refs.json" "$work/raw-refs.json"
    cp "$here/../../cs/models/va.cs" "$work/author/Base.cs"
    cp "$here/../../cs/Runtime.cs" "$work/author/Runtime.cs"
    cp "$study/native-study/cs/InputBook.cs" "$work/author/InputBook.cs"
    if [[ -n ${CS_FAST_SOURCE:-} ]]; then
        cp "$CS_FAST_SOURCE" "$work/author/Edited.cs"
    elif [[ $revision == base ]]; then
        cp "$work/author/Base.cs" "$work/author/Edited.cs"
    else
        patch --quiet --output "$work/author/Edited.cs" "$work/author/Base.cs" "$here/model/$revision.patch"
    fi
    bootstrap_start=$(date +%s%N)
    dotnet build "$dotnet_dir/gen/Gen/Gen.csproj" -c Release --disable-build-servers > "$work/logs/prepared-emitter.log" 2>&1
    dotnet build "$work/bridge/Bridge.csproj" -c Release --disable-build-servers > "$work/logs/source-bridge.log" 2>&1
    generation_start=$(date +%s%N)
    dotnet "$dotnet_dir/gen/Gen/bin/Release/net10.0/Gen.dll" "$work/plan.json" f64 loop "$work/Prepared.cs" > "$work/logs/prepared-generate.log" 2>&1
    edit_start=$(date +%s%N)
    dotnet "$work/bridge/bin/Release/net10.0/Bridge.dll"         "$work/author/Base.cs" "$work/author/Edited.cs" "$work/author/Runtime.cs" "$work/author/InputBook.cs"         "$work/Prepared.cs" "$work/worker/Model.g.cs" "$work/bridge.json" "${CS_FAST_LOWERING:-prepared-equivalent}" | tee "$work/logs/source-generate.jsonl"
    compile_start=$(date +%s%N)
    sed -e "s|@SRC@|$dotnet_dir/src|g" -e 's|@MAIN@|Backend.LoopMain|'         -e "s|@EXTRA@|<Compile Include=\"$dotnet_dir/src/Loop.cs\" />|" -e 's|@DEFS@|;LOOPFORM|'         "$dotnet_dir/src/Backend.csproj.in" > "$work/worker/Backend.csproj"
    dotnet build "$work/worker/Backend.csproj" -c Release --disable-build-servers > "$work/logs/worker-build.log" 2>&1
    build_end=$(date +%s%N)
    jq -n --argjson bootstrap "$bootstrap_start" --argjson generate "$generation_start" --argjson edit "$edit_start"         --argjson compile "$compile_start" --argjson end "$build_end"         '{tools_s:(($generate-$bootstrap)/1e9),prepared_generation_s:(($edit-$generate)/1e9),roslyn_edit_s:(($compile-$edit)/1e9),worker_compile_s:(($end-$compile)/1e9)}' > "$work/compile-timing.json"
    if diff -u --label Prepared.cs --label Model.g.cs "$work/Prepared.cs" "$work/worker/Model.g.cs" > "$work/generated.diff"; then
        [[ $revision == base ]]
    else
        [[ $? == 1 && $revision != base ]]
    fi
    jq -n --arg revision "$revision" --arg commit "$loop" --argjson columns "$columns"         '{kind:"prepared-kernel-edit-bridge",revision:$revision,prepared_commit:$commit,columns:$columns}' > "$work/build.json"
    (
        cd "$work"
        sha256sum va.base.json plan.json Prepared.cs author/*.cs worker/Model.g.cs worker/Backend.csproj worker/bin/Release/net10.0/{Backend.dll,Backend.deps.json,Backend.runtimeconfig.json}             pinned/$backend/dotnet/src/{Loop.cs,Data.cs,R.cs,Backend.csproj.in} pinned/$backend/dotnet/gen/Gen/Gen.cs             bridge/Bridge.{cs,csproj} bridge.json build.json raw-data.json raw-refs.json > identity.sha256
    )
    ;;
run)
    [[ $# -ge 3 && $# -le 4 ]] || usage
    book=$1
    workers=$2
    report=$(realpath -m "$3")
    raw=$(realpath "${4:-$study/round2/va-inputs}")
    (cd "$work" && sha256sum -c identity.sha256 --quiet)
    # The prepared assumptions and field layout are part of the compiled plan.
    cmp <(jq -S . "$raw/data.json") <(jq -S . "$work/raw-data.json")
    cmp <(jq -S . "$raw/refs.json") <(jq -S . "$work/raw-refs.json")
    jq -e '.points == 23 and .T == 735 and .timing_policies == 6647' "$raw/results.json" >/dev/null
    mapfile -t fields < <(jq -r '.inputs.fields[] | select(.role != "scalar") | .name' "$work/plan.json")
    fields+=(point_id)
    raw_parent=${TMPDIR:-$(dirname "$report")}
    mkdir -p "$raw_parent"
    raw_out=$(mktemp -d "$raw_parent/cs-fast-raw.XXXXXXXX")
    (
        cd "$raw"
        for name in "${fields[@]}"; do
            size=$(jq -er --arg name "$name" '.[$name].shape|reduce .[] as $n (8; . * $n)' data.json)
            [[ $(stat -c %s "data/$name.bin") == "$size" ]]
            sha256sum "data/$name.bin"
        done
        sha256sum data.json refs.json
    ) > "$raw_out/input.sha256"
    PILOT_CPU_SORT=0 PILOT_REPS=${PILOT_REPS:-1} dotnet "$work/worker/bin/Release/net10.0/Backend.dll"         "$raw" "$book" "$workers" "$raw_out" va > "$raw_out/worker.json"
    jq -e '.ok and .errors.flags == 0 and .errors.policies == 0' "$raw_out/worker.json" >/dev/null
    mkdir -p "$report"
    [[ -z $(find "$report" -mindepth 1 -maxdepth 1 -print -quit) ]]
    values=$(jq -r .out "$raw_out/worker.json")
    cp "$values" "$report/values.bin"
    if [[ $book == shipped ]]; then
        cp "$raw_out/discrete_shipped.bin" "$report/discrete.bin"
        cp "$raw/data/point_id.bin" "$report/ids.bin"
        head -c 184 /dev/zero > "$report/flags.bin"
    fi
    hash() { sha256sum "$1" | cut -d' ' -f1; }
    image=$(hash "$work/worker/bin/Release/net10.0/Backend.dll")
    plan=$(hash "$work/plan.json")
    manifest=$(hash "$work/identity.sha256")
    generated=$(hash "$work/worker/Model.g.cs")
    input=$(hash "$raw_out/input.sha256")
    hashes=$(
        cd "$report"
        sha256sum *.bin | jq -Rn '[inputs | split("  ") | {(.[1]):.[0]}] | add'
    )
    jq -c --slurpfile build "$work/build.json" --arg image "$image" --arg plan "$plan"         --arg manifest "$manifest" --arg generated "$generated" --arg input "$input"         --argjson hashes "$hashes" --arg report "$report"         '. + $build[0] + {image:$image,plan:$plan,manifest_sha256:$manifest,generated_sha256:$generated,executable_sha256:$image,plan_sha256:$plan,input_sha256:$input,output_sha256:$hashes["values.bin"],hashes:$hashes,report:$report}'         "$raw_out/worker.json"
    ;;
*) usage ;;
esac
