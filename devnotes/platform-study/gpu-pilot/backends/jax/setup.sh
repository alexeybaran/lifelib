#!/usr/bin/env bash
# Installs the JAX back end's tool chain into backends/jax/.venv (idempotent, non-interactive, pinned versions).
#   PILOT_JAX_CUDA=auto (default) | cuda13 | cuda12 | cpu
#   auto: cuda13 if an NVIDIA GPU is visible (nvidia-smi, also /usr/lib/wsl/lib/nvidia-smi under WSL2), else cpu.
# cuda13: jax[cuda13]==0.12.1, CUDA 13 user-space libraries from pip wheels (CUDA 13.5 runtime, cuDNN 9.29, ptxas
#   13.5): needs an NVIDIA driver that supports CUDA 13 (R580 or later), no CUDA Toolkit. cuda12: jax[cuda12]==0.12.1
#   (CUDA 12.9 wheels), which a CUDA 13 driver also runs; use it if cuda13 fails on the laptop's driver.
# pandas: the data layer (data_layer.py) runs the stored models' Data formulas; modelx is not installed.
# The data layer reads the toolkit repository (modelx-benchmark-toolkit, branch pilot/base) checked out beside this
# repository, or at PILOT_JAX_TOOLKIT.
# Installs no NVIDIA driver and no CUDA Toolkit. Uses sudo apt-get only if python3-venv is missing.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYBASE="${PILOT_PYTHON_BASE:-python3}"
MODE="${PILOT_JAX_CUDA:-auto}"
if ! "$PYBASE" -c "import ensurepip, venv" >/dev/null 2>&1; then
  echo "python3-venv missing: installing it with apt" >&2
  sudo apt-get update -y && sudo apt-get install -y python3-venv
fi
[ -x "$HERE/.venv/bin/python" ] || "$PYBASE" -m venv "$HERE/.venv"
PIP=("$HERE/.venv/bin/python" -m pip install -q --disable-pip-version-check -c "$HERE/constraints.txt")
if [ "$MODE" = auto ]; then
  SMI="$(command -v nvidia-smi || true)"; [ -z "$SMI" ] && [ -x /usr/lib/wsl/lib/nvidia-smi ] && SMI=/usr/lib/wsl/lib/nvidia-smi
  if [ -n "$SMI" ] && "$SMI" -L >/dev/null 2>&1; then MODE=cuda13; else MODE=cpu; fi
fi
case "$MODE" in
  cpu)    "${PIP[@]}" "jax==0.12.1" "jaxlib==0.12.1" "numpy==2.3.5" "pandas==2.3.3" ;;
  cuda13) "${PIP[@]}" "jax[cuda13]==0.12.1" "numpy==2.3.5" "pandas==2.3.3" ;;
  cuda12) "${PIP[@]}" "jax[cuda12]==0.12.1" "numpy==2.3.5" "pandas==2.3.3" ;;
  *) echo "PILOT_JAX_CUDA must be auto, cuda13, cuda12 or cpu" >&2; exit 2 ;;
esac
"$HERE/.venv/bin/python" - <<'PYEOF'
import jax, jaxlib
jax.config.update("jax_enable_x64", True)
print("jax", jax.__version__, "jaxlib", jaxlib.__version__, "devices", jax.devices())
PYEOF
echo "setup.sh: JAX installed ($MODE) in $HERE/.venv" >&2
