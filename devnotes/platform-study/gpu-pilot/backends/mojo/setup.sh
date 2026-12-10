#!/usr/bin/env bash
# Installs the Mojo back end's tool chain on Linux (WSL2 Ubuntu 24.04): idempotent, non-interactive, user space.
#   .toolchain/venv : a Python venv with Mojo 1.2.0 and MAX 26.7.0 (the max.gpu Mojo package and GPU runtime),
#                     numpy, every version pinned in requirements.txt, all from PyPI.
# Network: pypi.org and files.pythonhosted.org only (pip). Mojo is not taken from any other host.
# System packages (sudo apt-get, only if missing): python3, python3-venv.
# Option --with-ptxas: also nvidia-cuda-nvcc-cu12==12.9.86 (ptxas only; gpu-check-cpu reports registers and spills).
# No NVIDIA driver and no CUDA Toolkit is installed or needed: Mojo compiles the kernel to PTX itself and the
# driver's libcuda (WSL: /usr/lib/wsl/lib) loads it. libnvidia-ml.so.1 from the driver is also used.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TC="$HERE/.toolchain"
PYBIN="${PYTHON:-python3}"
if ! command -v "$PYBIN" >/dev/null 2>&1 || ! "$PYBIN" -c "import venv, ensurepip" >/dev/null 2>&1; then
  echo "setup: installing python3 and python3-venv (apt)" >&2
  sudo apt-get update -y && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y python3 python3-venv
fi
mkdir -p "$TC"
install() {
  if [ ! -x "$TC/venv/bin/python" ]; then
    "$PYBIN" -m venv "$TC/venv"
  fi
  "$TC/venv/bin/python" -m pip install --quiet --disable-pip-version-check -r "$HERE/requirements.txt"
}
install
if ! "$TC/venv/bin/mojo" --version >/dev/null 2>&1; then   # a venv moved or broken: make it again
  echo "setup: recreating $TC/venv" >&2
  rm -rf "$TC/venv"
  install
fi
if [ "${1:-}" = "--with-ptxas" ]; then
  "$TC/venv/bin/python" -m pip install --quiet --disable-pip-version-check nvidia-cuda-nvcc-cu12==12.9.86
fi
"$TC/venv/bin/mojo" --version >&2
echo "setup: ok ($("$TC/venv/bin/mojo" --version))" >&2
