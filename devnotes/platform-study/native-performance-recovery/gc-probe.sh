#!/usr/bin/env bash
# Inspect the unmodified recursive control in a separate, untimed process.
set -euo pipefail
home=${POC5_HOME:?set to the replay output directory}
dir=$(mktemp -d "$home/profile/gc.XXXXXXXX")
pilot="$home/controls/recursive-source/pilot/dotnet/src/Pilot/bin/Release/net10.0/Pilot.dll"
cat > "$dir/Probe.csproj" <<'EOF'
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><TargetFramework>net10.0</TargetFramework></PropertyGroup>
</Project>
EOF
cat > "$dir/StartupHook.cs" <<'EOF'
using System;
using System.Runtime;
using System.Runtime.InteropServices;
using System.Text.Json;

public static class StartupHook
{
    public static void Initialize() => Console.WriteLine(JsonSerializer.Serialize(new {
        runtime = RuntimeInformation.FrameworkDescription,
        server_gc = GCSettings.IsServerGC,
        gc_latency = GCSettings.LatencyMode.ToString(),
        processor_count = Environment.ProcessorCount,
        requested_server_gc = Environment.GetEnvironmentVariable("DOTNET_gcServer"),
        requested_tiering = Environment.GetEnvironmentVariable("DOTNET_TieredCompilation"),
        requested_pgo = Environment.GetEnvironmentVariable("DOTNET_TieredPGO")
    }));
}
EOF
dotnet build "$dir/Probe.csproj" -c Release --disable-build-servers > "$dir/build.log"
export DOTNET_STARTUP_HOOKS="$dir/bin/Release/net10.0/Probe.dll"
export DOTNET_gcServer=1 PILOT_VARIANT=tuned-pgo
unset DOTNET_TieredCompilation
exit_code=0
dotnet "$pilot" --help > "$dir/runtime.log" 2> "$dir/stderr.log" || exit_code=$?
test "$exit_code" = 2
jq -e 'has("server_gc") and has("processor_count")' "$dir/runtime.log" >/dev/null
cat "$dir/runtime.log"
