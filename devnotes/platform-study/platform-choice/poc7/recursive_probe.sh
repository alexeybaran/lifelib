#!/usr/bin/env bash
# Run after building the opt-in driver in RUN/native/cs. Never rewrites its contents.
set -euo pipefail
here=$(realpath "$(dirname "$0")")
export RUN=$(realpath "${RUN:?set RUN to a PoC 7 scratch directory}")
source "$here/runtime.sh"
driver="$RUN/native/cs/driver"
(
    cd "$driver"
    sha256sum --quiet --check host.sha256
    pin=$(jq -er .toolkit "$here/freeze.json")
    hash=$(jq -er --arg pin "$pin" '.[] | select(.path=="pilot/dotnet/src/Runtime/Runtime.cs" and .revision==$pin) | .sha256' handover.json)
    grep -Fxq "$hash  ./Toolkit.cs" inputs.sha256
)
folder=$(mktemp -d "$RUN/recursive-probe.XXXXXXXX")
cp "$here/recursive_probe.cs" "$here/recursive_probe.csproj" "$folder"
cd "$folder"
echo "$folder" >&2
export CS_HANDOVER=1
dotnet build recursive_probe.csproj -c Release --disable-build-servers >&2
dotnet bin/Release/net10.0/recursive_probe.dll | tee checks.jsonl
