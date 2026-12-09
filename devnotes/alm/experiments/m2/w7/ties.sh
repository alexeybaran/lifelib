#!/bin/sh
# Ties of a prebuilt compiled model to its build: each case in a fresh process of the clean venv
# venv-tie (no C compiler on PATH), kernels swapped between cases with uv (wheels only).
# -> results/ties.jsonl.  Not a timing run (no quiet-run needed; runs are short).
set -e
cd "$(dirname "$0")"
W=/root/alm_build/m2/w7
V=$W/venv-tie
SP=$V/lib/python3.13/site-packages
inst() { uv pip install -q --python $V/bin/python --no-deps --reinstall "$@" 2>&1 | grep -v UV_NATIVE || true; }
T() { W7_TIE="$1" W6_BUILD=${W6B:-$W/empty_native} sh nocc.sh $V ties.py $2 $3 || true; }
# 0 the wheels as built: import and run
inst $W/wheels/cp313/dist/nkern-*.whl
T base import; T base run 100
# 1 a kernel with a changed C signature (k_mv's month a C long), same version number
inst $W/wheels/cp313/dist_sig/nkern-*.whl
T sig import; T sig run 100
# 2 a kernel whose cdef class KBookB has a different C layout (a member added first)
inst $W/wheels/cp313/dist_layout/nkern-*.whl
T layout import; T layout run 100
# 3 NumPy's bundled OpenBLAS not where the Linux pip wheel puts it (numpy.libs moved; the
#   loader still finds it through LD_LIBRARY_PATH): as with NumPy from conda, macOS, Windows
inst $W/wheels/cp313/dist/nkern-*.whl
mv $SP/numpy.libs $SP/numpy_blas_moved
LD_LIBRARY_PATH=$SP/numpy_blas_moved T noblas import
LD_LIBRARY_PATH=$SP/numpy_blas_moved T noblas run 100
# 4 the same with kbook's plain-order fallback (variant plainblas)
inst $W/wheels/cp313/dist_plainblas/nkern-*.whl
LD_LIBRARY_PATH=$SP/numpy_blas_moved T noblas_plainblas import
LD_LIBRARY_PATH=$SP/numpy_blas_moved T noblas_plainblas run 100
mv $SP/numpy_blas_moved $SP/numpy.libs
LD_LIBRARY_PATH= T plainblas_with_blas run 100
inst $W/wheels/cp313/dist/nkern-*.whl
# 5 declared ranges: W6's form C compiled for i < 541, on the 5,000-instrument book
W6B=/root/alm_build/m2/w6/C541 T ranges ranges
# 6 a data type other than the sample's for one array Reference
T dtype dtype float32; T dtype dtype int64
echo TIES done
