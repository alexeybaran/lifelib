import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from almopt import Model, Index, A, INF          # noqa: E402,F401
from cookbook.data import NAMES, KEYS            # noqa: E402,F401
