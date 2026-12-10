#!/usr/bin/env bash
# The reference entry: the pilot's C# loop form and its two GPU routes (CuPy/NVRTC, ILGPU) behind the common commands.
# Needs python3 with numpy (cupy for the GPU route a), and .NET 10 (PILOT_DOTNET or dotnet on PATH).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "${PILOT_PYTHON:-python3}" "$HERE/adapter.py" "$@"
