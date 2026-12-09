"""W6 environment: m2/ on sys.path, the W6 native build (ALM_NATIVE, default
/root/alm_build/m2/w6/native), the modelx fork and the modelx-cython worktree of N1 (c2)
unless W6_MXCY names another, N1's ``ref`` (path set-up: ``ref.setup(n)``)."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
M2 = HERE.parents[2] / 'm2'
N1 = HERE.parent / 'n1'
os.environ.setdefault('ALM_NATIVE', '/root/alm_build/m2/w6/native')
MXCY = os.environ.get('W6_MXCY', '/home/user/alm_build/m2-n1-mxcy')
for p in ('/home/user/alm_build/m2-modelx', MXCY):
    if p not in sys.path:
        sys.path.insert(0, p)
sys.path.insert(0, str(N1))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(M2))
import env  # noqa: E402
env.setup()
import ref  # noqa: E402  (N1's: setup of the path; its run() is the contract (a) reference)
import nhost  # noqa: E402
nhost.load()
