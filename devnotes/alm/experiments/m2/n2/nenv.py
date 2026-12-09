"""N2 environment: m2/ on sys.path, the N2 native build, the modelx and modelx-cython forks."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
M2 = HERE.parents[2] / 'm2'
os.environ.setdefault('ALM_NATIVE', '/root/alm_build/m2/n2/native')
for p in ('/home/user/alm_build/m2-modelx', os.environ.get('N1_MXCY', '/home/user/alm_build/m2-n1-mxcy')):
    if p not in sys.path:
        sys.path.insert(0, p)
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(M2))
import env  # noqa: E402
env.setup()
import ref  # noqa: E402  (setup of the path, the reference runs)
