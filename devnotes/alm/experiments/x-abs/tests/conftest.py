import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / 'tests'))
kern = os.environ.get('XABS_KERN')            # a compiled loankernel directory, else the .py
sys.path.insert(0, str(HERE))
if kern:
    sys.path.insert(0, kern)
