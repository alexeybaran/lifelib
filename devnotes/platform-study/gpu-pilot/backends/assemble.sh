#!/usr/bin/env bash
# Assemble the seven back ends (and the Python-hosted extra) into this folder from the branches the
# platform agents push to. Usage: assemble.sh TOOLKIT_CLONE LIFELIB_CLONE. Records the commits in ASSEMBLED.md.
set -euo pipefail
T=$1; L=$2; B=$L/devnotes/platform-study/gpu-pilot/backends
git -C "$T" fetch -q origin pilot/julia pilot/rust pilot/dotnet pilot/codon pilot/mojo pilot/incumbent
git -C "$L" fetch -q origin claude/gpu-backend-jax
{ echo "# Assembled back ends"; echo; echo "| platform | source | commit |"; echo "|---|---|---|"; } > "$B/ASSEMBLED.md"
take() { # platform branch path
  rm -rf "${B:?}/$1"; mkdir -p "$B/$1"
  git -C "$T" archive "origin/$2" "$3" | tar -x -C "$B/$1" --strip-components="$(echo "$3" | awk -F/ '{print NF}')"
  echo "| $1 | toolkit $2:$3 | $(git -C "$T" rev-parse --short "origin/$2") |" >> "$B/ASSEMBLED.md"
}
take julia  pilot/julia     pilot/julia/gpu-backend/julia
take rust   pilot/rust      pilot/rust/gpu-backend/rust
take dotnet pilot/dotnet    pilot/dotnet/gpu-backend/dotnet
take codon  pilot/codon     pilot/codon/gpu-backend/codon
take mojo   pilot/mojo      pilot/mojo/gpu-backend/mojo
take cpp    pilot/incumbent pilot/incumbent/gpu-backend/cpp
take python pilot/incumbent pilot/incumbent/gpu-backend/python
rm -rf "$B/jax"; mkdir -p "$B/jax"
git -C "$L" archive FETCH_HEAD devnotes/platform-study/gpu-pilot/backends/jax | tar -x -C "$B/jax" --strip-components=5
echo "| jax | lifelib claude/gpu-backend-jax | $(git -C "$L" rev-parse --short FETCH_HEAD) |" >> "$B/ASSEMBLED.md"
