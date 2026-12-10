#!/bin/bash
# ptxcount.sh TAG [env...]: build the f32 gpu form of the four models with the given generation switches and write
# the PTX float64 counts (PILOT_PTX_ONLY) to scratch/ptx-TAG/<m>.json
cd /home/user/alexeybaran/lifelib-gpu/devnotes/platform-study/gpu-pilot/backends/dotnet
TAG=$1; shift
export DOTNET_ROOT=$PWD/.toolchain/dotnet PATH=$PWD/.toolchain/dotnet:$PATH
O=/tmp/claude-0/s/529584997043/scratchpad/g/ptx-$TAG; mkdir -p $O
for m in myga ulsg va dv01; do
  rm -rf build/$m/gpu-f32
  env "$@" ./run.sh gpu-build $m f32 > $O/$m-build.json || { echo build fail $m; cat $O/$m-build.json; continue; }
  PILOT_PTX_ONLY=1 PILOT_REPS=0 dotnet build/$m/gpu-f32/bin/Release/net10.0/Backend.dll gpu-check-cpu "$(cat build/$m/prepared_dir)" check $O/$m $m "$PWD" > $O/$m.json
done
