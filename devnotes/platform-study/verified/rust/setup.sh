#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
cp -r ../../gpu-pilot/backends/rust build/
# Same checksums, pinned stable version and host dependency lock. Omit NVPTX.
sed '/^rustup toolchain install "\$NIGHTLY"/,$d' build/rust/setup.sh > build/rust/host.sh
sed -i '/^rustup toolchain install/i rustup set auto-self-update disable' build/rust/host.sh
echo '(cd "$HERE/host" && cargo "+$STABLE" fetch --locked >&2)' >> build/rust/host.sh
bash build/rust/host.sh
