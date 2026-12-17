#!/usr/bin/env bash
# Build once per client in private scratch. Reuse the P5 Roslyn compiler and data loader.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
cp "$here"/../../native-performance-recovery/cs/{*.cs,Trial.csproj} .
cp "$here"/../../native-study/cs/InputBook.cs .
cp "$here"/Resident.cs Program.cs
if [[ ${POC7_HANDOVER:-0} == 1 ]]; then bash "$here/../poc7/stage_native_cs.sh" "$work"; fi
export HOME=$work DOTNET_CLI_HOME=$work DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
dotnet build Trial.csproj --disable-build-servers -c Release >&2
dotnet bin/Release/net10.0/Trial.dll "${POC7_RESIDENT_DRIVER:-${RUN:-/tmp/p6}/native/cs/driver}" "$work"
