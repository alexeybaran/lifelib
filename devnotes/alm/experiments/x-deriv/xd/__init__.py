"""X-DERIV experiment package.  The compiled leg kernel (``xd_legkern``, built by
``build_kernel.py`` outside the repository) replaces ``xd.legkern`` unless XD_PURE=1."""
import os
import sys

KERNEL = "python"
_build = os.environ.get("XD_BUILD", os.path.expanduser("~/alm_build/x-deriv/build"))
if os.environ.get("XD_PURE") != "1" and os.path.isdir(_build):
    if _build not in sys.path:
        sys.path.insert(0, _build)
    try:
        import xd_legkern as _lk
        sys.modules[__name__ + ".legkern"] = _lk
        legkern = _lk
        KERNEL = "compiled"
    except ImportError:
        pass
