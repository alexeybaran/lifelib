#!/usr/bin/env bash
set -euo pipefail
if [[ -n ${POC7_CSV_ROOT:-} ]]; then
    POC7_CSV_ROOT=$(realpath -e "$POC7_CSV_ROOT")
    export POC7_CSV_ROOT
fi
cd "$(dirname "$0")"
if [[ -n ${POC7_CSV_ROOT:-} && ! -f CsvBook.cs ]]; then
    echo "Missing native CSV loader CsvBook.cs" >&2
    exit 1
fi
sdk=$(realpath "$(command -v dotnet)")
out=${POC5_OUT:-/workspace/poc5-out}/cs
books=${POC4_BOOKS:-/workspace/poc5-books}
mkdir -p "$out"
out=$(realpath "$out")
if [[ ${POC7_ACTIVE_VECTOR:-0} == 1 ]]; then
    export CS_REDUCTION=active-vector
fi
if [[ ${1:-} == timing ]]; then
    exec "$sdk" "$out/driver/bin/Trial.dll" "$out/driver" "$out" "$@"
fi
if [[ -n ${CS_REUSE_DRIVER:-} ]]; then
    if [[ -n ${CS_EDIT:-} || -n ${CS_BOOK:-} || ${CS_ISOLATE:-0} == 1 || ${1:-} == build-driver ]]; then
        printf '%s\n' 'A shared driver supports only its staged inputs and sources. Use a fresh stage for this command.' >&2
        exit 64
    fi
    driver=$(realpath "$CS_REUSE_DRIVER")
    exec "$sdk" "$driver/bin/Trial.dll" "$driver" "$out" "$@"
fi
work=$(mktemp -d "${CS_SCRATCH:-$out}/stage.XXXXXXXX")
mkdir -p "$work"/{books,bin,home}
sha256sum ./*.cs ./*.csproj replay.sh isolated.sh models/*.cs ../../native-study/cs/InputBook.cs > "$work/source.sha256"
cp ./*.cs Trial.csproj "$work/"
if [[ ${POC7_HANDOVER:-0} == 1 ]]; then
    # Scratch drivers can point back to the pinned study checkout. Older
    # harnesses supplied a file path instead of its containing directory.
    native_dir=${POC7_NATIVE_DIR:-../../platform-choice/poc7}
    if [[ -z ${POC7_NATIVE_DIR:-} && -n ${POC7_STAGE:-} ]]; then
        native_dir=$(dirname "$POC7_STAGE")
    fi
    bash "$native_dir/stage_native_cs.sh" "$work"
    cp "$work/handover.json" "$out/"
elif [[ ${POC7_CS_BENCHMARK:-0} == 1 ]]; then
    POC7_HANDOVER=0 bash "${POC7_NATIVE_DIR:-../../platform-choice/poc7}/stage_native_cs.sh" "$work"
fi
cp ../../native-study/cs/InputBook.cs "$work/"
cp models/*.cs ../../verified/contract.json "$work/"
if [[ -n ${POC7_CSV_ROOT:-} ]]; then
    # CSV supplies all policy fields, including tax basis and text metadata.
    for fixture in ../../native-study/fixtures/*.json; do
        jq '{assumptions}' "$fixture" > "$work/${fixture##*/}"
    done
else
    cp ../../native-study/fixtures/*.json "$work/"
fi
for item in va:va myga:myga ulsg:unseen 3:3 4:4 h2:h2 override:override; do
    dest="$work/books/${item%:*}"
    src="${item#*:}"
    case $src in
        3|4|h2) dir="$books/$src";;
        override) dir="${CS_BOOK:-}";;
        *) dir="../../round2/$src-inputs";;
    esac
    if [[ -d "$dir" ]]; then
        mkdir "$dest"
        cp "$dir/refs.json" "$dest/"
        if [[ -z ${POC7_CSV_ROOT:-} ]]; then
            cp -r "$dir"/{data,data.json} "$dest/"
        fi
        jq '{points, T, timing_policies, quantities} + (if has("calls") then {calls} else {} end)' "$dir/results.json" > "$dest/results.json"
    fi
done
if [[ -n ${CS_EDIT:-} ]]; then cp "$CS_EDIT" "$work/edit-$1.cs"; fi
entry=$PWD
cd "$work"
export DOTNET_ROOT="$(dirname "$sdk")" DOTNET_CLI_HOME="$work/home" DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1
sed -i '/<ItemGroup>/a\    <Compile Remove="va.cs;myga.cs;ulsg.cs;h1.cs;h2.cs;edit-*.cs"/>' Trial.csproj
if [[ -n ${POC7_CSV_ROOT:-} ]]; then
    shopt -s nullglob
    tables=("$POC7_CSV_ROOT"/{fixed_deferred_annuity,variable_annuity,guaranteed_ul}/*.csv)
    shopt -u nullglob
    (( ${#tables[@]} > 0 )) || { echo "No product CSVs under $POC7_CSV_ROOT" >&2; exit 1; }
    sha256sum ./*.cs ./*.json ./*.csproj books/*/*.json "${tables[@]}" > inputs.sha256
else
    sha256sum ./*.cs ./*.json ./*.csproj books/*/*.json books/*/data/*.bin > inputs.sha256
fi
if [[ ${CS_ISOLATE:-0} == 1 ]]; then
    exec bash "$entry/isolated.sh" "$work" "$DOTNET_ROOT" "$out" "$@"
fi
export PATH="$DOTNET_ROOT"
dotnet build Trial.csproj -c Release --disable-build-servers >&2
/bin/mkdir -p "$out/driver/bin"
/bin/cp -r bin/Release/net10.0/Trial.* bin/Release/net10.0/Microsoft.CodeAnalysis*.dll "$out/driver/bin/"
/bin/cp -r books ./*.json "$out/driver/"
/bin/cp va.cs myga.cs ulsg.cs h1.cs h2.cs inputs.sha256 source.sha256 "$out/driver/"
(
    cd "$out/driver"
    /usr/bin/sha256sum bin/* > host.sha256
)
if [[ ${1:-} == build-driver ]]; then
    printf '%s\n' "$out/driver"
    exit 0
fi
exec dotnet bin/Release/net10.0/Trial.dll . "$out" "$@"
