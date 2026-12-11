#!/usr/bin/env bash
# aot1.sh MODEL [prec] [src_state] [dst_state]: NativeAOT publish of a state's build (same generated code), define AOT
C=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet-speed
export DOTNET_ROOT=$C/.toolchain/dotnet PATH=$C/.toolchain/dotnet:$PATH DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1
export NUGET_PACKAGES=$C/.toolchain/nuget
m=${1:-myga}; p=${2:-f64}; src=${3:-b3-hist}; dst=${4:-b5-aot}
mkdir -p $C/$dst/$m
cp $C/$src/$m/inputs_dir $C/$dst/$m/
d=$C/$dst/$m/loop-$p
rm -rf $d; cp -a $C/$src/$m/loop-$p $d; rm -rf $d/bin $d/obj
sed -i 's|<DefineConstants>$(DefineConstants);\(.*\)</DefineConstants>|<DefineConstants>$(DefineConstants);\1;AOT</DefineConstants>|' $d/Backend.csproj
grep -q ';AOT<' $d/Backend.csproj || { echo "AOT define not set"; exit 1; }
cd $d
t0=$(date +%s.%N)
dotnet publish -c Release -nologo -v q -r linux-x64 -p:PublishAot=true -p:IlcInstructionSet=native -p:CppCompilerAndLinker=gcc \
  -p:UseSharedCompilation=false -nodeReuse:false > $d/aot.log 2>&1; rc=$?
t1=$(date +%s.%N)
dotnet build-server shutdown > /dev/null 2>&1 || true
mkdir -p $d/bin/Release/net10.0/native && cp $d/bin/Release/net10.0/linux-x64/publish/Backend $d/bin/Release/net10.0/native/Backend 2>/dev/null
echo "$dst $m $p: publish rc=$rc $(awk -v a=$t0 -v b=$t1 'BEGIN{printf "%.1f s", b-a}') warnings: $(grep -c 'warning IL' $d/aot.log)"
