#!/usr/bin/env bash
# Tool chain of the Rust back end, for WSL2 Ubuntu 24.04 (or any x86-64 Linux). Idempotent, non-interactive,
# user-space, pinned. Installs nothing NVIDIA: the GPU route needs only the driver's libcuda (WSL2 provides it in
# /usr/lib/wsl/lib); the CUDA Toolkit is not needed (rustc writes the PTX, the driver JIT-compiles it).
#
#   ./setup.sh            rustup 1.28.2 (sha256-checked) into backends/rust/.toolchain;
#                         Rust 1.97.0 (host) and nightly-2026-11-20 with nvptx64-nvidia-cuda, rust-src,
#                         llvm-tools, llvm-bitcode-linker (kernel); fetch the locked crates (cudarc 0.19.10, libm
#                         0.2.15, serde_json 1.0.145)
#   ./setup.sh --ptxas    also a venv backends/rust/.venv with the nvidia-cuda-nvcc 13.0.88 wheel, for
#                         gpu-check-cpu's ptxas step (optional)
# System packages (sudo apt-get, only if missing): a C linker (build-essential), curl, python3.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUSTUP_VERSION=1.28.2
RUSTUP_SHA256=20a06e644b0d9bd2fbdbfd52d42540bdde820ea7df86e92e533c073da0cdd43c
STABLE=1.97.0
NIGHTLY=nightly-2026-11-20

need=()
command -v cc >/dev/null 2>&1 || need+=(build-essential)
command -v curl >/dev/null 2>&1 || need+=(curl)
command -v python3 >/dev/null 2>&1 || need+=(python3)
if [ ${#need[@]} -gt 0 ]; then
  sudo apt-get update -y && sudo apt-get install -y "${need[@]}"
fi

export RUSTUP_HOME="$HERE/.toolchain/rustup" CARGO_HOME="$HERE/.toolchain/cargo"
export PATH="$CARGO_HOME/bin:$PATH"
if [ ! -x "$CARGO_HOME/bin/rustup" ]; then
  mkdir -p "$HERE/.toolchain"
  tmp="$HERE/.toolchain/rustup-init"
  curl -sSfL -o "$tmp" "https://static.rust-lang.org/rustup/archive/$RUSTUP_VERSION/x86_64-unknown-linux-gnu/rustup-init"
  echo "$RUSTUP_SHA256  $tmp" | sha256sum -c - >&2
  chmod +x "$tmp"
  "$tmp" -y --no-modify-path --profile minimal --default-toolchain none >&2
fi
rustup toolchain install "$STABLE" --profile minimal >&2
rustup toolchain install "$NIGHTLY" --profile minimal -c rust-src,llvm-tools,llvm-bitcode-linker \
  -t nvptx64-nvidia-cuda >&2
(cd "$HERE/host" && cargo "+$STABLE" fetch --locked >&2)
(cd "$HERE/kernel" && cargo "+$NIGHTLY" fetch --locked >&2)
(cd "$HERE/prep" && cargo "+$STABLE" fetch --locked >&2)

if [ "${1:-}" = "--ptxas" ]; then
  [ -x "$HERE/.venv/bin/pip" ] || python3 -m venv "$HERE/.venv"
  "$HERE/.venv/bin/pip" install -q nvidia-cuda-nvcc==13.0.88 >&2
fi
echo "{\"platform\": \"rust\", \"setup\": \"ok\", \"rustc\": \"$(rustc +$STABLE -V)\", \"nightly\": \"$(rustc +$NIGHTLY -V)\"}"
