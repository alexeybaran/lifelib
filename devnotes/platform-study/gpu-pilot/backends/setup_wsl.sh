#!/usr/bin/env bash
# Set-up of the back-end runs inside WSL2 Ubuntu 24.04 on the laptop (or any Ubuntu 24.04 with an NVIDIA GPU).
#
#   bash backends/setup_wsl.sh [--platforms all|none|julia,rust,...] [--toolkit DIR] [--dry-run]
#
# Installs nothing NVIDIA into Linux: under WSL2 the Windows driver serves the GPU (libcuda in /usr/lib/wsl/lib).
# No platform needs the CUDA Toolkit: NVRTC, nvJitLink, libdevice and ptxas come from NVIDIA's pip wheels inside each
# platform's own folder. Steps:
#   1. apt: build tools, git, curl, unzip, xz, Python 3 with venv and headers (sudo is asked for once);
#   2. backends/.venv: numpy and psutil, for the runner, the checkers and the precision test;
#   3. the toolkit repository (modelx-benchmark-toolkit, branch pilot/base, private: the owner's GitHub credentials),
#      sparse, beside lifelib or at --toolkit DIR: Codon's tool chain comes from it (pilot-package/toolchains/codon);
#   4. each platform's own backends/<platform>/setup.sh, in turn (all = julia rust dotnet codon mojo cpp jax; python,
#      the Python-hosted extra, only when named). Known needs, all handled by those scripts:
#        julia   Julia 1.13.4 and CUDA.jl 6.6.0 with pinned CUDA 13.0 artifacts (user space);
#        rust    rustup, Rust 1.97.0 and the pinned nightly-2026-11-20 with nvptx64 (user space);
#        dotnet  .NET SDK 10.0.405, ILGPU 1.5.3, libnvvm and libdevice from NVIDIA's nvidia-nvvm wheel;
#        codon   Codon 0.20.8 from the toolkit repository (step 3), NVRTC from NVIDIA's wheel;
#        mojo    Mojo 1.2.0 and MAX 26.7.0 by pip into its own venv;
#        cpp     g++ and OpenMP; NVRTC and nvJitLink libraries from NVIDIA's wheels;
#        jax     jax[cuda13] 0.12.1 by pip (PILOT_JAX_CUDA=cuda12 if the driver refuses CUDA 13 wheels);
#   5. checks: nvidia-smi, the driver's libcuda, each tool chain's version line.
# Everything printed is also written to backends/results-laptop/setup.txt. A platform whose set-up fails is
# reported and the rest goes on; the runner then records that platform's errors.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../../../.." && pwd)"
OUT="$HERE/results-laptop"; mkdir -p "$OUT"
LOG="$OUT/setup.txt"; : > "$LOG"
PLATFORMS="all"; DRY=0
TOOLKIT="$(dirname "$REPO")/modelx-benchmark-toolkit"
while [ $# -gt 0 ]; do
  case "$1" in
    --platforms) PLATFORMS="$2"; shift 2;;
    --toolkit) TOOLKIT="$2"; shift 2;;
    --dry-run) DRY=1; shift;;
    *) echo "unknown argument $1"; exit 2;;
  esac
done
[ "$PLATFORMS" = all ] && PLATFORMS="julia,rust,dotnet,codon,mojo,cpp,jax"
log() { echo "$*" | tee -a "$LOG"; }
run() { log "+ $*"; if [ "$DRY" = 0 ]; then "$@" 2>&1 | tee -a "$LOG"; return "${PIPESTATUS[0]}"; fi; }
fail=0; failed=""

log "== GPU (from the Windows driver)"
if [ -x /usr/lib/wsl/lib/nvidia-smi ]; then SMI=/usr/lib/wsl/lib/nvidia-smi; else SMI="$(command -v nvidia-smi || true)"; fi
if [ -n "$SMI" ]; then run "$SMI" || fail=1; else log "nvidia-smi not found: WSL GPU support is missing (README-LAPTOP-WSL.md step 1)"; fail=1; fi
grep -qi microsoft /proc/version && log "running under WSL: $(uname -r)" || log "not WSL: $(uname -r)"
ls /usr/lib/wsl/lib/libcuda.so.1 >/dev/null 2>&1 && log "driver libcuda: /usr/lib/wsl/lib/libcuda.so.1" \
  || log "libcuda.so.1 not in /usr/lib/wsl/lib (GPU commands will fail)"

log "== apt packages"
run sudo apt-get update -y
run sudo apt-get install -y build-essential git curl unzip xz-utils ca-certificates gawk python3 python3-venv \
    python3-dev pkg-config || fail=1

log "== Python venv backends/.venv (runner, checkers, precision test)"
PY="$HERE/.venv/bin/python"
[ -x "$PY" ] || run python3 -m venv "$HERE/.venv" || fail=1
run "$PY" -m pip install -q --upgrade pip
run "$PY" -m pip install -q "numpy==2.5.3" "psutil" || fail=1

log "== toolkit repository (Codon's tool chain): $TOOLKIT"
if [[ ",$PLATFORMS," == *",codon,"* ]]; then
  if [ ! -d "$TOOLKIT/pilot-package/toolchains/codon" ]; then
    run git clone --depth 1 --branch pilot/base --filter=blob:none --sparse \
        https://github.com/alexeybaran/modelx-benchmark-toolkit.git "$TOOLKIT" \
      && run git -C "$TOOLKIT" sparse-checkout set pilot-package/toolchains/codon pilot-package/models \
      || log "toolkit clone failed (needs the owner's GitHub credentials); codon's setup.sh will try its own clone"
  fi
  [ -d "$TOOLKIT/pilot-package/toolchains/codon" ] && export CODON_TOOLCHAIN_DIR="$TOOLKIT/pilot-package/toolchains/codon"
fi

log "== platforms' own set-up"
for p in ${PLATFORMS//,/ }; do
  [ "$p" = none ] && break
  d="$HERE/$p"
  if [ -f "$d/setup.sh" ]; then
    log "-- $p: setup.sh"
    t0=$(date +%s)
    if (cd "$d" && run bash ./setup.sh); then log "-- $p: ok ($(( $(date +%s) - t0 )) s)"
    else log "-- $p: setup.sh FAILED ($(( $(date +%s) - t0 )) s); the run goes on, that platform will report errors"
         fail=1; failed="$failed $p"; fi
  else
    log "-- $p: no setup.sh"; fail=1; failed="$failed $p"
  fi
done

log "== checks"
run "$PY" -c "import numpy; print('numpy', numpy.__version__)"
run git --version; run gcc --version
log "== next"
log "$PY backends/runner/run_platforms.py --stage quick     # then --stage full"
[ "$fail" = 0 ] && log "set-up: OK" || log "set-up: finished WITH PROBLEMS:$failed (see above)"
exit "$fail"
