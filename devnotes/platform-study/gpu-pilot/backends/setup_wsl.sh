#!/usr/bin/env bash
# Set-up of the back-end runs inside WSL2 Ubuntu on the laptop (or any Ubuntu 22.04/24.04 with an NVIDIA GPU).
#
#   bash backends/setup_wsl.sh [--platforms all|none|julia,rust,...] [--cuda-toolkit] [--dry-run]
#
# Installs, without touching the GPU driver (under WSL2 the Windows NVIDIA driver serves the GPU; never install a
# Linux NVIDIA driver inside WSL):
#   - apt: build tools, git, Python 3 with venv and headers, curl, unzip (sudo is asked for once);
#   - backends/.venv: numpy, psutil, CuPy for CUDA 13 with NVIDIA's NVRTC/runtime/crt wheels, cuda-bindings and
#     nvidia-nvjitlink (the reference entry's route a and the checks without a GPU);
#   - the .NET 10 SDK in ~/.dotnet (the reference entry's C# loop and ILGPU route; the .NET platform);
#   - --cuda-toolkit: the CUDA Toolkit from NVIDIA's WSL-Ubuntu repository (no driver in it), for platforms whose
#     GPU route needs nvcc or libdevice;
#   - each platform's own backends/<platform>/setup.sh (written by that platform's agent), when it exists.
# Everything printed is also written to backends/results-laptop/setup.txt.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$HERE/results-laptop"; mkdir -p "$OUT"
LOG="$OUT/setup.txt"; : > "$LOG"
PLATFORMS="all"; TOOLKIT=0; DRY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --platforms) PLATFORMS="$2"; shift 2;;
    --cuda-toolkit) TOOLKIT=1; shift;;
    --dry-run) DRY=1; shift;;
    *) echo "unknown argument $1"; exit 2;;
  esac
done
log() { echo "$*" | tee -a "$LOG"; }
run() { log "+ $*"; if [ "$DRY" = 0 ]; then "$@" 2>&1 | tee -a "$LOG"; return "${PIPESTATUS[0]}"; fi; }
fail=0

log "== GPU (from the Windows driver)"
if [ -x /usr/lib/wsl/lib/nvidia-smi ]; then SMI=/usr/lib/wsl/lib/nvidia-smi; else SMI="$(command -v nvidia-smi || true)"; fi
if [ -n "$SMI" ]; then run "$SMI" || fail=1; else log "nvidia-smi not found: WSL GPU support is missing (see README-LAPTOP-WSL.md step 1)"; fail=1; fi
grep -qi microsoft /proc/version && log "running under WSL: $(uname -r)" || log "not WSL: $(uname -r)"

log "== apt packages"
run sudo apt-get update -y
run sudo apt-get install -y build-essential git curl unzip ca-certificates python3 python3-venv python3-dev pkg-config || fail=1

log "== Python venv backends/.venv"
PY="$HERE/.venv/bin/python"
[ -x "$PY" ] || run python3 -m venv "$HERE/.venv" || fail=1
run "$PY" -m pip install --upgrade pip
run "$PY" -m pip install "numpy==2.5.3" "psutil" "cupy-cuda13x==14.2.0" "nvidia-cuda-nvrtc==13.5.*" \
    "nvidia-cuda-runtime==13.5.*" "nvidia-cuda-crt==13.5.*" "cuda-bindings==13.5.1" "nvidia-nvjitlink==13.5.*" || fail=1

log "== .NET 10 SDK in ~/.dotnet"
if [ ! -x "$HOME/.dotnet/dotnet" ]; then
  run curl -sSL -o /tmp/dotnet-install.sh https://dot.net/v1/dotnet-install.sh || fail=1
  run bash /tmp/dotnet-install.sh --version 10.0.405 --install-dir "$HOME/.dotnet" || fail=1
fi
export PILOT_DOTNET="$HOME/.dotnet/dotnet" DOTNET_CLI_TELEMETRY_OPTOUT=1

if [ "$TOOLKIT" = 1 ]; then
  log "== CUDA Toolkit (NVIDIA WSL-Ubuntu repository: toolkit only, no driver)"
  run curl -sSL -o /tmp/cuda-keyring.deb https://developer.download.nvidia.com/compute/cuda/repos/wsl-ubuntu/x86_64/cuda-keyring_1.1-1_all.deb || fail=1
  run sudo dpkg -i /tmp/cuda-keyring.deb && run sudo apt-get update -y
  run sudo apt-get install -y cuda-toolkit-13-5 || run sudo apt-get install -y cuda-toolkit-13-0 || fail=1
  log "add to ~/.bashrc: export PATH=/usr/local/cuda/bin:\$PATH"
fi

log "== platforms' own set-up"
if [ "$PLATFORMS" != "none" ]; then
  for d in "$HERE"/*/; do
    p="$(basename "$d")"
    case "$p" in schedule|runner|reference|results-*|.venv) continue;; esac
    if [ "$PLATFORMS" != "all" ] && [[ ",$PLATFORMS," != *",$p,"* ]]; then continue; fi
    if [ -f "$d/setup.sh" ]; then
      log "-- $p: setup.sh"
      run bash "$d/setup.sh" || { log "-- $p: setup.sh FAILED (the run goes on; that platform will report errors)"; fail=1; }
    else
      log "-- $p: no setup.sh yet"
    fi
  done
fi

log "== checks"
run "$PY" - <<'EOF' || fail=1
try:
    import cupy
    p = cupy.cuda.runtime.getDeviceProperties(0)
    k = cupy.RawKernel(r'extern "C" __global__ void f(double* y){ int i = threadIdx.x; y[i] = pow(1.0 + i, 1.0 / 12.0); }', "f")
    y = cupy.zeros(32); k((1,), (32,), (y,))
    print("CuPy", cupy.__version__, "GPU", p["name"], "NVRTC", cupy.cuda.nvrtc.getVersion(),
          "double-precision kernel ran:", float(y[5]))
except Exception as e:
    print("CuPy check FAILED:", type(e).__name__, e)
EOF
[ -x "$PILOT_DOTNET" ] && run "$PILOT_DOTNET" --version
run "$PY" --version; run git --version; run gcc --version
log "== next"
log "export PILOT_DOTNET=$HOME/.dotnet/dotnet DOTNET_CLI_TELEMETRY_OPTOUT=1"
log "$PY backends/runner/run_platforms.py --quick      # then without --quick"
[ "$fail" = 0 ] && log "set-up: OK" || log "set-up: finished WITH PROBLEMS (see above)"
exit "$fail"
