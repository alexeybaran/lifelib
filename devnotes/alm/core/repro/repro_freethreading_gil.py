"""Build note (not a modelx defect): a Cython extension without the directive
``freethreading_compatible=True`` re-enables the GIL when imported on free-threaded CPython
3.14t ("The global interpreter lock (GIL) has been enabled to load module ..."), silently
serialising every collect worker.  ``build_ext.py`` now sets the directive.  This script shows
the state of the running interpreter after importing the kernels.
usage: ALMCORE_PATH=~/alm_build/core1/pkg314t ~/.venv-alm-ft/bin/python repro_freethreading_gil.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import almcore_path  # noqa: E402
almcore_path.setup()
import almcore.assetlib.legkern  # noqa: E402,F401
import almcore.marketlib.context  # noqa: E402,F401
print('GIL enabled after importing the kernels:', getattr(sys, '_is_gil_enabled', lambda: True)())
