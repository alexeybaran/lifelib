"""W14 environment: m2/ and w0/ on sys.path, the W14 native build (ALM_NATIVE, default the -O3
build /root/alm_build/m2/w14/native), modelx m2-modelx and modelx-cython alm/m2-n1 (read-only),
the worktree root (lifelib with dv01_sec_lite)."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
M2 = HERE.parents[2] / 'm2'
OUT = Path('/root/alm_build/m2/w14')
os.environ.setdefault('ALM_NATIVE', str(OUT / 'native'))
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
MXCY = os.environ.get('W0_MXCY', '/home/user/alm_build/m2-n1-mxcy')
MODELX = '/home/user/alm_build/m2-modelx'
WT = str(HERE.parents[4])
for p in (WT, MODELX, MXCY):
    if p not in sys.path:
        sys.path.insert(0, p)
sys.path.insert(0, str(HERE.parent / 'w0'))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(M2))
import env  # noqa: E402
env.setup()
