#!/usr/bin/env bash
# Codon back end set-up for WSL2 Ubuntu 24.04 (idempotent, non-interactive; installs no NVIDIA driver; no Python).
#
# 1. System packages (apt, only if missing): g++ (the CPU check of the kernel source), xz-utils, git, curl, unzip,
#    ca-certificates.
# 2. Codon 0.20.8: the relocatable build kept in the toolkit repository (alexeybaran/modelx-benchmark-toolkit,
#    branch pilot/base, folder pilot-package/toolchains/codon/: the archive codon-0.20.8-linux-x86_64.tar.xz in
#    parts, its sha256 and install-codon.sh). Where the parts come from, in this order:
#      a. CODON_TOOLCHAIN_DIR, a folder holding those files (e.g. an existing toolkit checkout's
#         pilot-package/toolchains/codon);
#      b. otherwise a shallow single-branch sparse clone of the toolkit repository, branch pilot/base, into
#         .toolchain/toolkit (the repository is private: git uses the owner's GitHub credentials; override the URL
#         with CODON_TOOLKIT_URL).
#    install-codon.sh (sh, xz, tar) reassembles the parts, checks sha256 715da8e6...64f83 and unpacks into
#    .toolchain/codon-0.20.8-linux-x86_64 (backends/codon/.toolchain, git-ignored).
# 3. NVRTC 13.0.88 (compiles the generated CUDA C++ at gpu-build): NVIDIA's wheel nvidia-cuda-nvrtc 13.0.88 from
#    PyPI's file host, downloaded with curl, checked with sha256sum, unpacked with unzip into .toolchain/nvrtc
#    (libnvrtc.so.13 and libnvrtc-builtins.so.13.0). No CUDA Toolkit; the run uses the driver's libcuda.so.1.
# 4. The Codon generator (gen.codon -> build/tools/gen), built once.
# 5. The model folders for data-prep (the native data layer): the toolkit's pilot-package/models (beside the Codon
#    parts in CODON_TOOLCHAIN_DIR's checkout, or in the same sparse clone); PILOT_MODELS_DIR overrides. Recorded in
#    .toolchain/models.path.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TC="$HERE/.toolchain"
NAME="codon-0.20.8-linux-x86_64"
NVRTC_URL="https://files.pythonhosted.org/packages/c3/68/483a78f5e8f31b08fb1bb671559968c0ca3a065ac7acabfc7cee55214fd6/nvidia_cuda_nvrtc-13.0.88-py3-none-manylinux2010_x86_64.manylinux_2_12_x86_64.whl"
NVRTC_SHA256="ad9b6d2ead2435f11cbb6868809d2adeeee302e9bb94bcf0539c7a40d80e8575"
mkdir -p "$TC"

# 1. system packages
need=()
command -v g++ >/dev/null || need+=(g++)
command -v xz >/dev/null || need+=(xz-utils)
command -v git >/dev/null || need+=(git)
command -v curl >/dev/null || need+=(curl ca-certificates)
command -v unzip >/dev/null || need+=(unzip)
if [ ${#need[@]} -gt 0 ]; then
  echo "[codon setup] apt-get install ${need[*]}"
  SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
  $SUDO apt-get update -y -qq
  $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${need[@]}"
fi

# 2. Codon (and the toolkit's model folders, step 5)
PARTS="${CODON_TOOLCHAIN_DIR:-}"
if [ -z "$PARTS" ]; then
  URL="${CODON_TOOLKIT_URL:-https://github.com/alexeybaran/modelx-benchmark-toolkit.git}"
  if [ ! -d "$TC/toolkit/.git" ]; then
    echo "[codon setup] cloning $URL (branch pilot/base, shallow, sparse)"
    git clone --depth 1 --single-branch --branch pilot/base --filter=blob:none --sparse "$URL" "$TC/toolkit"
  fi
  git -C "$TC/toolkit" sparse-checkout set pilot-package/toolchains/codon pilot-package/models
  PARTS="$TC/toolkit/pilot-package/toolchains/codon"
fi
MODELS="${PILOT_MODELS_DIR:-$(cd "$PARTS/../.." 2>/dev/null && pwd)/models}"
if [ -d "$MODELS" ]; then echo "$MODELS" > "$TC/models.path"; echo "[codon setup] model folders: $MODELS"
else echo "[codon setup] model folders not found at $MODELS (data-prep needs PILOT_MODELS_DIR)"; fi
if [ -x "$TC/$NAME/bin/codon" ]; then
  echo "[codon setup] Codon present: $TC/$NAME"
else
  [ -f "$PARTS/install-codon.sh" ] || { echo "[codon setup] no install-codon.sh in $PARTS" >&2; exit 1; }
  PARTS_DIR="$PARTS" sh "$PARTS/install-codon.sh" "$TC"
fi
"$TC/$NAME/bin/codon" --version

# 3. NVRTC
LIB="$TC/nvrtc/nvidia/cu13/lib/libnvrtc.so.13"
if [ -f "$LIB" ]; then
  echo "[codon setup] NVRTC present: $LIB"
else
  mkdir -p "$TC/dl"
  W="$TC/dl/$(basename "$NVRTC_URL")"
  [ -f "$W" ] || curl -fsSL -o "$W.part" "$NVRTC_URL" && { [ -f "$W" ] || mv "$W.part" "$W"; }
  echo "$NVRTC_SHA256  $W" | sha256sum -c - || { echo "[codon setup] NVRTC wheel: sha256 mismatch" >&2; rm -f "$W"; exit 1; }
  rm -rf "$TC/nvrtc"; mkdir -p "$TC/nvrtc"
  unzip -q "$W" 'nvidia/*' -d "$TC/nvrtc"
  [ -f "$LIB" ] || { echo "[codon setup] $LIB missing after unpacking" >&2; exit 1; }
  echo "[codon setup] NVRTC 13.0.88: $LIB"
fi

# 4. the Codon generator
mkdir -p "$HERE/build/tools"
if [ ! -x "$HERE/build/tools/gen" ] || [ "$HERE/gen.codon" -nt "$HERE/build/tools/gen" ]; then
  cp "$HERE/gen.codon" "$HERE/build/tools/"
  t0=$(date +%s.%N)
  "$TC/$NAME/bin/codon" build -release -exe -o "$HERE/build/tools/gen" "$HERE/build/tools/gen.codon"
  awk -v a="$t0" -v b="$(date +%s.%N)" 'BEGIN { printf "%.6f\n", b - a }' > "$HERE/build/tools/gen.build_s"
  echo "[codon setup] generator built in $(cat "$HERE/build/tools/gen.build_s") s"
fi

# 5. the native data layer's recipes (speed round: compiled here, once, instead of on data-prep's first use;
#    data-prep still rebuilds one whose source is newer). Same command and timing file as run.sh's codon_tool.
for R in myga_data ulsg_data va_data; do
  exe="$HERE/build/tools/$R"; newer=0
  for f in "$HERE/data/$R.codon" "$HERE/data/csvlib.codon" "$HERE/data/pio.codon"; do [ "$f" -nt "$exe" ] && newer=1; done
  if [ ! -x "$exe" ] || [ $newer = 1 ]; then
    cp "$HERE/data/$R.codon" "$HERE/data/csvlib.codon" "$HERE/data/pio.codon" "$HERE/build/tools/"
    t0=$(date +%s.%N)
    "$TC/$NAME/bin/codon" build -release -exe -o "$exe" "$HERE/build/tools/$R.codon" > "$HERE/build/tools/$R.log" 2>&1 \
      || { echo "[codon setup] building $R failed: $(tail -c 2000 "$HERE/build/tools/$R.log")" >&2; exit 1; }
    awk -v a="$t0" -v b="$(date +%s.%N)" 'BEGIN { printf "%.6f\n", b - a }' > "$HERE/build/tools/$R.build_s"
    echo "[codon setup] data recipe $R built in $(cat "$HERE/build/tools/$R.build_s") s"
  fi
done

if [ -e /usr/lib/wsl/lib/libcuda.so.1 ] || ldconfig -p 2>/dev/null | grep -q libcuda.so.1; then
  echo "[codon setup] libcuda.so.1 found (the GPU runs can use the driver)"
else
  echo "[codon setup] libcuda.so.1 not found: gpu-run needs the NVIDIA driver (WSL2: the Windows driver)"
fi
echo "[codon setup] done"
