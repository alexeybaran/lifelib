"""N3 environment: m2/ and n1/ on sys.path, N3's native build (same source as N1's), modelx-cython
alm/m2-n3 and modelx m2-modelx; the liability builds and books."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
N1 = HERE.parent / 'n1'
M2 = HERE.parents[2] / 'm2'
OUT = Path('/root/alm_build/m2/n3')
os.environ.setdefault('ALM_NATIVE', str(OUT / 'native'))
MXCY = os.environ.get('N3_MXCY', '/home/user/alm_build/m2-n3-mxcy')
MODELX = '/home/user/alm_build/m2-modelx'
WT = str(HERE.parents[4])                      # the worktree root (lifelib with dv01_sec_lite)
for p in (WT, MODELX, MXCY):
    if p not in sys.path:
        sys.path.insert(0, p)
sys.path.insert(0, str(N1))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(M2))
import env  # noqa: E402
env.setup()
import ref  # noqa: E402,F401  (N1's reference: setup of the path, the reference runs)

LIAB_BUILD = Path(os.environ.get('N3_LIAB', str(OUT / 'b' / 'liab_O3')))
BOOKS = {7: Path('/root/alm_build/m2/s0a/inputs/twins_p60'),
         14: Path('/root/alm_build/m2/s0a/inputs/shipped_p60')}
