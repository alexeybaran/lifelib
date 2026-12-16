#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk=$(realpath "$(command -v dotnet)")
out=${POC4_OUT:-/workspace/poc4-out}/cs
books=${POC4_BOOKS:-/workspace/poc4-books}
mkdir -p "$out"
out=$(realpath "$out")
if [[ ${1:-} == timing ]]; then
    exec "$sdk" "$out/driver/bin/Trial.dll" "$out/driver" "$out" "$@"
fi
work=$(mktemp -d)
mkdir -p "$work"/{books,bin,home}
cp *.cs Trial.csproj "$work/"
cp ../../native-study/cs/InputBook.cs "$work/"
sed -i '/Compile Include/d' "$work/Trial.csproj"
cp ../../native-study/cs/models/*.cs ../../native-study/fixtures/*.json ../../authoring-trial/edits/*/*.cs ../../verified/contract.json "$work/"
for item in va:va myga:myga ulsg:unseen 3:3 4:4 h2:h2; do
    dest="$work/books/${item%:*}"
    src="${item#*:}"
    case $src in
        3|4|h2) dir="$books/$src";;
        *) dir="../../round2/$src-inputs";;
    esac
    if [[ -d "$dir" ]]; then
        mkdir "$dest"
        cp -r "$dir"/{data,data.json,refs.json} "$dest/"
        jq '{points, T, timing_policies, quantities} + (if has("calls") then {calls} else {} end)' "$dir/results.json" > "$dest/results.json"
    fi
done
if [[ -n ${CS_EDIT:-} ]]; then cp "$CS_EDIT" "$work/edit-$1.cs"; fi
cd "$work"
# Limit PATH to the SDK. No candidate execution requires Python or a foreign worker.
export DOTNET_ROOT="$(dirname "$sdk")" DOTNET_CLI_HOME="$work/home" DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1
printf 'staging %s out %s\n' "$work" "$out" >&2
sed -i '/<ItemGroup>/a\    <Compile Remove="va.cs;myga.cs;ulsg.cs;h1.cs;h2.cs;edit-*.cs"/>' Trial.csproj
sha256sum *.cs *.json *.csproj books/*/*.json books/*/data/*.bin > "$out/inputs.sha256"
if [[ ${CS_ISOLATE:-0} == 1 ]]; then
    cp "$out/inputs.sha256" inputs.sha256
    exec bash "$OLDPWD/isolated.sh" "$work" "$DOTNET_ROOT" "$out" "$@"
fi
export PATH="$DOTNET_ROOT"
dotnet build Trial.csproj -c Release --disable-build-servers >&2
/bin/mkdir -p "$out/driver/bin"
/bin/cp -r bin/Release/net10.0/Trial.* bin/Release/net10.0/Microsoft.CodeAnalysis*.dll "$out/driver/bin/"
/bin/cp -r books *.json "$out/driver/"
exec dotnet bin/Release/net10.0/Trial.dll . "$out" "$@"
