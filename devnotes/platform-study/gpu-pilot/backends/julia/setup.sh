#!/usr/bin/env bash
# Julia back end: install the tool chain in user space under this folder (idempotent, non-interactive).
#   Julia 1.13.4 (official x86_64-linux-gnu archive, sha256 pinned) -> .toolchain/
#   packages from Manifest.toml (CUDA.jl 6.6.0, JSON 1.13.4) and their artifacts -> .depot/
#   CUDA 13.0 runtime and compiler artifacts (pinned in LocalPreferences.toml); no CUDA Toolkit, no driver.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VER=1.13.4
URL=https://julialang-s3.julialang.org/bin/linux/x64/1.13/julia-1.13.4-linux-x86_64.tar.gz
SHA=cf1658f13b91facccd57d41464d7125a0e48a1d24f49062d71532d04d4ec4130
JULIA="$HERE/.toolchain/julia-$VER/bin/julia"
if [ ! -x "$JULIA" ]; then
    mkdir -p "$HERE/.toolchain"
    curl -sSfL -o "$HERE/.toolchain/julia.tar.gz" "$URL"
    echo "$SHA  $HERE/.toolchain/julia.tar.gz" | sha256sum -c -
    tar -xzf "$HERE/.toolchain/julia.tar.gz" -C "$HERE/.toolchain"
    rm -f "$HERE/.toolchain/julia.tar.gz"
fi
export JULIA_DEPOT_PATH="$HERE/.depot"
"$JULIA" -O3 --project="$HERE" -e 'using Pkg; Pkg.instantiate(); Pkg.precompile(); using CUDA; @info "CUDA.jl" pkgversion(CUDA) CUDA.functional()' >&2
"$JULIA" --version
