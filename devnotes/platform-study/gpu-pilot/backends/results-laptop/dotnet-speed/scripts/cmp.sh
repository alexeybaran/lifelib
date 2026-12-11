#!/usr/bin/env bash
# cmp.sh A B [models]: interleaved comparison of build states A and B of the speed copy
C=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet-speed
cd $C && python3 compare.py ~/ddiag/speed "$1" "$C/$1" "$2" "$C/$2" ${3:-} 2>&1 | tail -8
