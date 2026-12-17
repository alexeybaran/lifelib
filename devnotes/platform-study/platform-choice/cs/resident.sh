#!/usr/bin/env bash
# Build once per client in private scratch. Reuse the P5 Roslyn compiler and data loader.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
driver=${POC7_RESIDENT_DRIVER:-${RUN:-/tmp/p6}/native/cs/driver}
if [[ -n ${POC7_CSV_ROOT:-} ]]; then
    POC7_CSV_ROOT=$(realpath -e "$POC7_CSV_ROOT")
    export POC7_CSV_ROOT
    # A resident session owns its model, assumptions and report schema.
    # Policy and market tables are read from source every time Load runs.
    driver="$work/session"
    mkdir -p "$driver/books/va"
    jq '{assumptions}' "$here/../../native-study/fixtures/va.json" > "$driver/va.json"
    cp "$here/../../round2/va-inputs/refs.json" "$driver/books/va/"
    jq '{points,T,timing_policies,quantities} + (if has("calls") then {calls} else {} end)' \
        "$here/../../round2/va-inputs/results.json" > "$driver/books/va/results.json"
    sha256sum "$POC7_CSV_ROOT/variable_annuity"/*.csv > "$driver/csv.sha256"
fi
cd "$work"
cp "$here"/../../native-performance-recovery/cs/{*.cs,Trial.csproj} .
cp "$here"/../../native-study/cs/InputBook.cs .
cp "$here"/Resident.cs Program.cs
if [[ ${POC7_HANDOVER:-0} == 1 ]]; then bash "$here/../poc7/stage_native_cs.sh" "$work"; fi
export HOME=$work DOTNET_CLI_HOME=$work DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
dotnet build Trial.csproj --disable-build-servers -c Release >&2
if [[ -n ${POC7_CSV_ROOT:-} ]]; then
    cp "$here/../../native-performance-recovery/cs/models/va.cs" "$driver/"
fi
dotnet bin/Release/net10.0/Trial.dll "$driver" "$work"
if [[ -n ${POC7_CSV_ROOT:-} ]]; then sha256sum --quiet -c "$driver/csv.sha256"; fi
