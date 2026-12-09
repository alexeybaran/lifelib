#!/bin/sh
# Candidate 4: W6 form K compiled for 3.14t, run without a compiler, GIL asserted off.
# Steps (run under quiet-run; the K_ft build itself is build_model.py with venv-ft-build):
#   1. wheel the 3.14t compiled package, install it into venv-ft
#   2. ftrun.py at 100 and 5,000, 1 and 4 threads, 3 processes each, in venv-ft (nocc.sh)
#   3. the same on 3.13 (venv-nocc, 1 and 4 threads) for the digests
#   4. nkern built without the free-threading directive (variant nofree) in a copy venv-ft-nofree
#   5. the cp313 compiled package put on sys.path of 3.14t (interpreter tie)
# -> results/ft.jsonl, results/ft_tie.txt
S=$(cd "$(dirname "$0")" && pwd)
W=/root/alm_build/m2/w7
set -x
if [ ! -f $W/wheels/models/ft_done ]; then
  $W/venv-ft-build/bin/python $S/wheels/model_wheel.py $W/models/K_ft/cy/W6K_nomx_cy $W/wheels/models w6k-model \
    && uv pip install -q --python $W/venv-ft/bin/python --reinstall-package w6k-model $W/wheels/models/w6k_model-0.1.0-cp314-cp314t-linux_x86_64.whl \
    && touch $W/wheels/models/ft_done
fi
for i in 1 2 3; do
  for n in 100 5000; do
    for th in 1 4; do
      sh $S/nocc.sh $W/venv-ft $S/ftrun.py $n $th
      sh $S/nocc.sh $W/venv-nocc $S/ftrun.py $n $th
    done
  done
done
# 4. no free-threading directive in nkern
if [ ! -d $W/venv-ft-nofree ]; then
  sh $S/wheels/build_wheels.sh /root/.venv-alm-ft/bin/python $W/wheels/cp314t nofree
  uv venv -q --python $W/venv-ft/bin/python $W/venv-ft-nofree
  uv pip install -q --python $W/venv-ft-nofree/bin/python numpy==2.5.5 pandas==3.1.2 scipy==1.18.1 highspy==1.16.0 \
    cython==3.3.2 $W/wheels/py/modelx-0.33.0-py3-none-any.whl $W/wheels/cp314t/dist/almcore-*.whl \
    $W/wheels/cp314t/dist/k17-*.whl $W/wheels/cp314t/dist_nofree/nkern-*.whl \
    $W/wheels/models/w6k_model-0.1.0-cp314-cp314t-linux_x86_64.whl
fi
for th in 1 4; do
  sh $S/nocc.sh $W/venv-ft-nofree $S/ftrun.py 100 $th
done
# 5. the 3.13 compiled package on 3.14t
SP313=$W/venv-nocc/lib/python3.13/site-packages
mkdir -p $W/tie313 && rm -rf $W/tie313/W6K_nomx_cy && cp -r $SP313/W6K_nomx_cy $W/tie313/
env -i HOME=/root PATH=$W/venv-ft/bin LANG=C.UTF-8 $W/venv-ft/bin/python -c "
import sys, traceback; sys.path.insert(0, '$W/tie313')
import importlib, importlib.machinery
print('extension suffixes', importlib.machinery.EXTENSION_SUFFIXES)
try:
    m = importlib.import_module('W6K_nomx_cy._mx_classes'); print('imported', m.__file__)
except BaseException as e:
    print('error', type(e).__name__, str(e)[:300]); traceback.print_exc()
" > $S/results/ft_tie.txt 2>&1
