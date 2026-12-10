#!/usr/bin/env bash
# Installs the .NET back end's tool chain into backends/dotnet/.toolchain (user space, idempotent, non-interactive,
# pinned versions, no Python):
#   dotnet/  .NET SDK 10.0.405 (Microsoft's dotnet-install.sh, --version pinned)
#   nuget/   ILGPU 1.5.3 and ILGPU.Algorithms 1.5.3 (restored by a first gpu-build), and the generator gen/Gen built
#   nvvm/    NVIDIA's nvidia-nvvm 13.5.79 wheel (libnvvm.so.4 + libdevice.10.bc) for the default GPU route
#            ilgpu-libdevice: fetched with curl, sha256-checked, unzipped (a wheel is a zip). No CUDA Toolkit.
#   nvcc/    NVIDIA's nvidia-cuda-nvcc 13.5.79 wheel, for ptxas in gpu-check-cpu only (the GPU runs do not use it)
# System packages, only if missing (sudo apt-get): curl, ca-certificates, unzip. It never installs an NVIDIA driver.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SDK=10.0.405
TC="$HERE/.toolchain"; mkdir -p "$TC"
need=()
command -v curl > /dev/null || need+=(curl ca-certificates)
command -v unzip > /dev/null || need+=(unzip)
if [ ${#need[@]} -gt 0 ]; then sudo apt-get update -y && sudo apt-get install -y "${need[@]}"; fi
if ! { [ -x "$TC/dotnet/dotnet" ] && "$TC/dotnet/dotnet" --list-sdks | grep -q "^$SDK "; }; then
  curl -sSfL -o "$TC/dotnet-install.sh" https://dot.net/v1/dotnet-install.sh
  bash "$TC/dotnet-install.sh" --version "$SDK" --install-dir "$TC/dotnet" --no-path
fi
wheel() {  # wheel DIR URL SHA256
  [ -f "$TC/$1/.ok" ] && return 0
  rm -rf "$TC/$1"; mkdir -p "$TC/$1"
  curl -sSfL -o "$TC/$1/w.whl" "$2"
  echo "$3  $TC/$1/w.whl" | sha256sum -c - > /dev/null
  (cd "$TC/$1" && unzip -q w.whl && rm -f w.whl)
  find "$TC/$1" -name ptxas -exec chmod +x {} +
  touch "$TC/$1/.ok"
}
wheel nvvm https://files.pythonhosted.org/packages/bb/4c/89a7e55be0f64b7895087bf910b95be32901eb1e6e0a77f0ec7e18504155/nvidia_nvvm-13.5.79-py3-none-manylinux2010_x86_64.manylinux_2_12_x86_64.whl \
  6344a46b0d656b8a895ccce0e6e8d0d367b323dccaa6d8c3b0018d6d06c7caa9
wheel nvcc https://files.pythonhosted.org/packages/04/c7/c61dd1cf982b3e2b35377ca3f0af5981684c08fc55c7628bd20a06ea3ffa/nvidia_cuda_nvcc-13.5.79-py3-none-manylinux2010_x86_64.manylinux_2_12_x86_64.whl \
  076e24caf034a5d4ccb55246047f60aa2ed66cd3af374b82b3fc5a6247ddf3ad
export DOTNET_ROOT="$TC/dotnet" NUGET_PACKAGES="$TC/nuget" DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1
"$HERE/run.sh" gpu-build myga f32 > /dev/null    # builds the generator and restores the NuGet packages once
echo "dotnet back end: SDK $("$TC/dotnet/dotnet" --version), ILGPU 1.5.3, libnvvm $(ls "$TC"/nvvm/nvidia/cu13/lib/libnvvm.so.4)"
