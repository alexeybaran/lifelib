#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
dst="${RUN:?select the study workspace}/exception23"
mkdir -p "$dst/offline"
cp "$src/StartupHook.cs" "$src/ExceptionProbe.csproj" "$dst"
cd "$dst"
export DOTNET_CLI_HOME="$PWD/.home"
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1
unset DOTNET_STARTUP_HOOKS P7_FIRST_CHANCE
mkdir -p offline
dotnet build ExceptionProbe.csproj -c Release --source "$PWD/offline" -m:1 -p:UseSharedCompilation=false
