#!/bin/sh
# The W7 virtual environments under /root/alm_build/m2/w7 (record of how they were made; package
# versions as installed).  Downloads come from the package index as binary wheels; nothing else.
#   venv-build     3.13, build venv: kernels, modelx, Cython, setuptools, monkeytype; modelx-cython
#                  from PYTHONPATH (the W7 compiler worktree), never installed
#   venv-nocc      3.13, clean run venv, NO compiler on PATH when run through nocc.sh: kernel wheels,
#                  the compiled model wheel and the exported model wheel
#   venv-tie       3.13, as venv-nocc, kernel wheels swapped by ties.sh
#   venv-np        3.13, numpy 2.2.6 instead of 2.5.5 (numpy tie)
#   venv-ft-build  3.14t, as venv-build
#   venv-ft        3.14t, clean run venv, as venv-nocc
W=/root/alm_build/m2/w7
P313=/usr/local/bin/python3.13
P314T=/root/.local/share/uv/python/cpython-3.14+freethreaded-linux-x86_64-gnu/bin/python3.14t
RUN="numpy==2.5.5 pandas==3.1.2 scipy==1.18.1 highspy==1.16.0 cython==3.3.2 $W/wheels/py/modelx-0.33.0-py3-none-any.whl"
BUILD="$RUN setuptools==84.2.1 libcst==1.9.0 monkeytype==23.3.0 openpyxl==3.1.5"   # openpyxl: lifelib model build (ft_lite)
K313="$W/wheels/cp313/dist/almcore-*.whl $W/wheels/cp313/dist/k17-*.whl $W/wheels/cp313/dist/nkern-*.whl"
K314T="$W/wheels/cp314t/dist/almcore-*.whl $W/wheels/cp314t/dist/k17-*.whl $W/wheels/cp314t/dist/nkern-*.whl"
case "$1" in
  build)    uv venv --python $P313 $W/venv-build && uv pip install --python $W/venv-build/bin/python $BUILD $K313 ;;
  nocc)     uv venv --python $P313 $W/venv-nocc && uv pip install --python $W/venv-nocc/bin/python $RUN $K313 \
              $W/wheels/models/w6k_model-0.1.0-cp313-cp313-linux_x86_64.whl $W/wheels/models/w6k_export-0.1.0-py3-none-any.whl ;;
  ft-build) uv venv --python $P314T $W/venv-ft-build && uv pip install --python $W/venv-ft-build/bin/python $BUILD $K314T ;;
  ft)       uv venv --python $P314T $W/venv-ft && uv pip install --python $W/venv-ft/bin/python $RUN $K314T ;;
  *) echo "usage: venvs.sh build|nocc|ft-build|ft"; exit 2 ;;
esac
