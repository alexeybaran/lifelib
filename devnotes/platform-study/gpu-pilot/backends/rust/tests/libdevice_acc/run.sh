#!/usr/bin/env bash
# Off-device accuracy of libdevice's __nv_pow, __nv_expm1, __nv_log1p and their f variants:
# libdevice.10.bc -> the six functions (llvm-link --only-needed) -> retargeted to x86-64, the NVVM intrinsics renamed
# to the C stand-ins in nvx.c (exact operations; the two approximate-reciprocal seeds become exact reciprocals, so
# the device may differ from this run in the last bits) -> ulp error against mpmath, glibc alongside.
# Needs: LLVM 18 (llvm-link, llc), clang, python3 with mpmath. Usage: tests/libdevice_acc/run.sh [samples per range]
set -euo pipefail
H="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; W=$(mktemp -d)
llvm-link --only-needed "$H/use.ll" "$H/../../.toolchain/libdevice/libdevice.10.bc" -S -o "$W/linked.ll"
python3 - "$W/linked.ll" "$W/x86.ll" <<'PY'
import re, sys
s = open(sys.argv[1]).read()
s = re.sub(r'^target datalayout = .*$', '', s, flags=re.M)
s = re.sub(r'^target triple = .*$', 'target triple = "x86_64-pc-linux-gnu"', s, flags=re.M)
s = re.sub(r'@llvm\.nvvm\.([a-z0-9_.]+)', lambda m: '@nvx_' + m.group(1).replace('.', '_'), s)
s = re.sub(r'"target-(cpu|features)"="[^"]*"', '', s)
s = re.sub(r'call float asm "rcp\.approx\.ftz\.f32 \$0,\$1;", "=f,f"\(float (%[0-9]+)\)[^\n]*',
           r'call float @nvx_rcp_approx_ftz_f(float \1)', s)
s += "\ndeclare float @nvx_rcp_approx_ftz_f(float)\n"
open(sys.argv[2], "w").write(s)
PY
llc -O2 -relocation-model=pic -filetype=obj "$W/x86.ll" -o "$W/x86.o"
clang -O2 -frounding-math -shared -fPIC -o "$W/libnvx.so" "$W/x86.o" "$H/nvx.c" -lm
python3 "$H/acc.py" "$W/libnvx.so" "${1:-20000}"
