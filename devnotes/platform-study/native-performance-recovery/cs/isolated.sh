#!/usr/bin/env bash
# Called by CS_ISOLATE=1 bash replay.sh amount2. Fresh staging and new mount namespace.
set -euo pipefail
stage=$1 sdk=$2 out=$3
shift 3
sandbox=(bwrap --unshare-all --die-with-parent --clearenv
    --ro-bind /usr/lib /usr/lib --ro-bind /usr/lib64 /usr/lib64
    --symlink usr/lib /lib --symlink usr/lib64 /lib64
    --ro-bind /etc/ld.so.cache /etc/ld.so.cache
    --ro-bind /etc/os-release /etc/os-release
    --ro-bind /usr/bin/strace /trace
    --ro-bind "$sdk" /sdk --proc /proc --dev /dev --tmpfs /tmp
    --bind "$stage" /trial --chdir /trial
    --setenv DOTNET_ROOT /sdk --setenv HOME /trial/home --setenv PATH /sdk
    --setenv DOTNET_CLI_HOME /trial/home --setenv DOTNET_CLI_TELEMETRY_OPTOUT 1
    --setenv DOTNET_NOLOGO 1 --setenv CS_MODE "${CS_MODE:-both}" --setenv CS_REPORT "${CS_REPORT:-full}")
roslyn=sdk/10.0.405/Roslyn/bincore
cp "$sdk/$roslyn"/Microsoft.CodeAnalysis{,.CSharp}.dll .
printf 'global using %s;\n' System System.Collections.Generic System.IO System.Linq System.Threading System.Threading.Tasks > Imports.cs
printf '%s\n' '{"runtimeOptions":{"tfm":"net10.0","framework":{"name":"Microsoft.NETCore.App","version":"10.0.0"}}}' > Trial.runtimeconfig.json
references=()
for f in "$sdk"/packs/Microsoft.NETCore.App.Ref/10.0.16/ref/net10.0/*.dll; do
    references+=("-r:/sdk/${f#"$sdk/"}")
done
"${sandbox[@]}" /sdk/dotnet "/sdk/$roslyn/csc.dll" -noconfig -nostdlib -optimize+ -deterministic -nullable:enable -target:exe -out:Trial.dll \
    "${references[@]}" -r:Microsoft.CodeAnalysis.dll -r:Microsoft.CodeAnalysis.CSharp.dll \
    Imports.cs Runtime.cs Compiler.cs RecursiveEmitter.cs ScheduledEmitter.cs InputBook.cs Models.cs Program.cs Timing.cs Query.cs
"${sandbox[@]}" /trace -f -qq -e trace=openat,execve -o /trial/open.log /sdk/dotnet Trial.dll . result "$@"
cp -r result/* "$out/"
cp open.log "$out/"
