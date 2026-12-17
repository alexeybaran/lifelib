# Temporary files, package caches and named .NET locks belong to this replay.
export HOME="$RUN/dotnet-home" TMPDIR="$RUN/dotnet-home/tmp" XDG_DATA_HOME="$RUN/dotnet-home/share"
mkdir -p "$HOME" "$TMPDIR" "$XDG_DATA_HOME"
export JULIA_DEPOT_PATH="${POC7_CONTROL_DEPOT:-$RUN/depot:}" JULIA_NUM_PRECOMPILE_TASKS=1 JULIA_PKG_PRECOMPILE_AUTO=0
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
