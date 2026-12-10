#!/usr/bin/env bash
# Tool chain of the Python/Cython back end on WSL2 Ubuntu 24.04 (idempotent, non-interactive, no NVIDIA driver):
# a venv beside this file with pinned wheels. System packages (build-essential = gcc and libgomp, python3-venv,
# python3-dev) come from backends/setup_wsl.sh. The GPU route needs the driver only (CUDA 13.0 or newer): NVRTC,
# nvJitLink and CuPy come as pip wheels; no CUDA Toolkit is needed.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
command -v python3 >/dev/null || { echo "python3 missing: sudo apt-get install -y python3 python3-venv python3-dev build-essential" >&2; exit 1; }
[ -x "$HERE/.venv/bin/python" ] || python3 -m venv "$HERE/.venv"
"$HERE/.venv/bin/python" -m pip install -q --disable-pip-version-check \
  numpy==2.5.5 cython==3.3.2 setuptools==84.2.1 \
  cupy-cuda13x==14.0.1 nvidia-cuda-nvrtc==13.0.88 nvidia-nvjitlink==13.0.88
"$HERE/.venv/bin/python" -c "import numpy, Cython, cupy; print('python back end tool chain ok:', numpy.__version__, Cython.__version__, cupy.__version__)"
