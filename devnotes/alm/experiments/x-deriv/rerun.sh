#!/usr/bin/env bash
# X-DERIV: rebuild the kernel and reproduce every headline number.
# First run ~6 min (instrument books are prepared through live BondPortfolio and cached in
# $XD_BUILD/../books); later runs ~2 min.  Timings pinned to core 0 (PLAN.md §1).
# Needs: the venv of the report (CPython 3.13, editable modelx + modelx-cython + lifelib,
# numpy, Cython>=3.3, QuantLib from PyPI) and a clone of lifelib-assets
# (BP_MODEL=/path/to/lifelib-assets/bond_portfolio/BondPortfolio, default ~/src/...).
set -euo pipefail
cd "$(dirname "$0")"
export XD_BUILD="${XD_BUILD:-$HOME/alm_build/x-deriv/build}"
PY="${PY:-$HOME/alm_build/x-deriv/venv/bin/python}"
OUT="results/rerun_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"
uptime | tee "$OUT/uptime_start.txt"
$PY -c "import QuantLib, Cython, numpy, sys; print('python', sys.version.split()[0], 'QuantLib', QuantLib.__version__, 'Cython', Cython.__version__, 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
$PY build_kernel.py > "$OUT/build.txt" 2>&1
$PY bench/audit_c.py "$XD_BUILD" --json "$OUT/audit_c.json" | tee "$OUT/audit_c.txt"
echo "== tests (H13 oracle, risk, no look-ahead, compiled == pure Python, receipts)"
$PY -m pytest -q tests/test_xderiv.py 2>&1 | tail -3 | tee "$OUT/pytest.txt"
$PY tests/oracle.py --json "$OUT/oracle.json" > "$OUT/oracle.txt"; grep worst "$OUT/oracle.txt"
XD_PURE=1 $PY tests/oracle.py > "$OUT/oracle_pure_python.txt"; grep worst "$OUT/oracle_pure_python.txt"
$PY tests/risk_oracle.py --json "$OUT/risk_oracle.json" | tee "$OUT/risk_oracle.txt" | tail -3
$PY tests/c15_dates.py --json "$OUT/c15_dates.json" > "$OUT/c15_dates.txt"
echo "== unit costs (2,000 instruments per family)"
taskset -c 0 $PY bench/bench_kernels.py unit --n 2000 --reps 9 --json "$OUT/unit_costs.json" | tee "$OUT/unit_costs.txt"
echo "== W2 risk snapshot (10,000 mixed instruments)"
taskset -c 0 $PY bench/bench_kernels.py w2 --n 10000 --reps 9 --json "$OUT/w2.json" | tee "$OUT/w2.txt"
echo "== portfolio: packages, netting sets, cash VM, stress month, identities, replay"
$PY portfolio/run.py --json "$OUT/portfolio.json" 2>&1 | grep -v UserWarning | tee "$OUT/portfolio.txt"
uptime | tee "$OUT/uptime_end.txt"
echo "results in $OUT"
