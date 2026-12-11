#!/usr/bin/env bash
# chk.sh STATE [prec]: the f64 checks (or f32 precision figures) of a state, against the main build's outputs
C=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet-speed
cd $C && ../.venv/bin/python checks.py $C/$1 $C/b0-main ${2:-f64}
