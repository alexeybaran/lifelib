"""W7 environment for runs against INSTALLED kernel wheels (almcore, nkern) and an installed
modelx: the W6 harness (``m2/``, N1's ``ref``, W6's ``w6alm`` / ``check``) without any source
or build directory of the kernels, modelx or modelx-cython on sys.path.

* ``ALMCORE_SRC`` -> a shim directory holding a no-op ``almcore_path`` and the core's ``model``
  package (a link): ``env.setup()`` then puts no almcore copy on sys.path, so ``almcore`` is the
  installed wheel.
* ``ALM_NATIVE`` -> an empty directory: ``nhost.load()`` finds ``nkern`` in site-packages.
* ``nenv`` (W6's environment, which inserts the modelx fork and a modelx-cython worktree) is
  replaced by this module in ``sys.modules`` before W6's modules import it.

Import this first.  ``where()`` reports the file each package was loaded from.
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALM = HERE.parents[2]
M2 = ALM / 'm2'
N1 = HERE.parent / 'n1'
W6 = HERE.parent / 'w6'
W7 = Path(os.environ.get('W7_OUT', '/root/alm_build/m2/w7'))
os.environ['ALMCORE_SRC'] = os.environ.get('W7_SHIM', str(W7 / 'shim'))
os.environ['ALM_NATIVE'] = os.environ.get('W7_NATIVE', str(W7 / 'empty_native'))
os.environ['ALM_KERN17'] = os.environ.get('W7_KERN17', str(W7 / 'empty_native'))
sys.modules['nenv'] = sys.modules[__name__]
for p in (str(N1), str(W6), str(HERE), str(M2)):
    if p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
import env  # noqa: E402
env.setup()
import ref  # noqa: E402
import nhost  # noqa: E402
nhost.load()

MXCY = os.environ.get('W6_MXCY', '')

from w7info import where, model_kernels  # noqa: E402,F401
