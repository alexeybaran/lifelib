#!/usr/bin/env bash
# Set-up of the C/C++ candidate (`cpp`) on Ubuntu 24.04 under WSL2 (also plain Ubuntu 24.04). Idempotent.
#
# Build time: g++ (GCC 13.3, Ubuntu 24.04's), OpenMP (libgomp, with GCC), python3 (standard library only: runs
#   gen.py, the schedule -> C++ generator, as on every platform; and downloads below).
# Run time:   the host program (C++), libgomp, libdl; for the GPU commands NVIDIA's NVRTC (compile CUDA C++) and the
#   CUDA driver (libcuda.so.1: the Windows NVIDIA driver provides it under WSL2, /usr/lib/wsl/lib); nvJitLink only
#   for the no-GPU check. No Python at run time.
#
# NVRTC 13.0.88 and nvJitLink 13.0.88 are taken from NVIDIA's own wheels on PyPI, used only as a download source:
# the wheel is fetched, its sha256 checked against PyPI's, and the shared libraries unpacked into .deps/lib.
# Nothing is installed into Python. Alternative, NVIDIA's CUDA repository for WSL-Ubuntu (instead of step 2):
#   wget https://developer.download.nvidia.com/compute/cuda/repos/wsl-ubuntu/x86_64/cuda-keyring_1.1-1_all.deb
#   sudo dpkg -i cuda-keyring_1.1-1_all.deb && sudo apt-get update
#   sudo apt-get install -y cuda-nvrtc-13-0 libnvjitlink-13-0
#   export PILOT_CUDA_LIBS=/usr/local/cuda-13.0/lib64      (run.sh uses .deps/lib otherwise)
# Do not install a Linux NVIDIA driver inside WSL2; the Windows driver serves the GPU.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NVRTC_VERSION=13.0.88
NVJITLINK_VERSION=13.0.88

# 1. compiler and tools (GCC 13 from Ubuntu 24.04; bc/awk/coreutils for run.sh)
if ! command -v g++ >/dev/null || ! command -v python3 >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y g++ python3 gawk
fi
echo "compiler: $(g++ --version | head -1)"

# 2. NVRTC and nvJitLink shared libraries into .deps/lib
mkdir -p "$HERE/.deps/lib" "$HERE/.deps/wheels"
python3 - "$HERE/.deps" "$NVRTC_VERSION" "$NVJITLINK_VERSION" <<'EOF'
import hashlib, json, os, sys, urllib.request, zipfile
deps, v_rtc, v_jl = sys.argv[1], sys.argv[2], sys.argv[3]
for pkg, ver in (("nvidia-cuda-nvrtc", v_rtc), ("nvidia-nvjitlink", v_jl)):
    meta = json.load(urllib.request.urlopen(f"https://pypi.org/pypi/{pkg}/{ver}/json"))
    files = [u for u in meta["urls"] if u["filename"].endswith(".whl") and "x86_64" in u["filename"]
             and "manylinux" in u["filename"]]
    if not files:
        sys.exit(f"{pkg} {ver}: no manylinux x86_64 wheel")
    u = files[0]
    path = os.path.join(deps, "wheels", u["filename"])
    if not os.path.exists(path):
        print("download", u["filename"])
        urllib.request.urlretrieve(u["url"], path)
    if hashlib.sha256(open(path, "rb").read()).hexdigest() != u["digests"]["sha256"]:
        os.remove(path)
        sys.exit(f"{u['filename']}: sha256 mismatch")
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if "/lib/" in n and ".so" in os.path.basename(n):
                with open(os.path.join(deps, "lib", os.path.basename(n)), "wb") as f:
                    f.write(z.read(n))
    print(pkg, ver, "ok")
EOF
ls "$HERE/.deps/lib"

# 3. the driver (information): present under WSL2 when the Windows NVIDIA driver is installed
if ls /usr/lib/wsl/lib/libcuda.so.1 >/dev/null 2>&1 || ldconfig -p | grep -q libcuda.so.1; then
    echo "CUDA driver library: found"
else
    echo "CUDA driver library: not found (GPU commands will report it; the CPU loop form does not need it)"
fi
command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,driver_version --format=csv,noheader || true
echo "setup done"
