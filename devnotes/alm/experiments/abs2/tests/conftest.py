import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import env  # noqa: E402

# the compiled library when built (ABS2_PYLIB=1 forces the Python sources)
_lib = env.BUILD / f'lib{env.TAG}'
if _lib.exists() and not os.environ.get('ABS2_PYLIB'):
    env.use_lib(True)
