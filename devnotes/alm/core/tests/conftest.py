import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import almcore_path  # noqa: E402,F401  (compiled copy unless ALMCORE_PURE=1)
