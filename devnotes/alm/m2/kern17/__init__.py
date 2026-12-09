"""X17 valuation kernels.  ``load()`` returns the compiled module (built by build.py into
/root/alm_build/m2/a2/kern17), raising if only the pure-Python source is importable."""


def load():
    import os
    import sys
    b = os.environ.get('ALM_KERN17', '/root/alm_build/m2/a2/kern17')
    if b not in sys.path:
        sys.path.insert(0, b)
    import importlib
    m = importlib.import_module('k17.vkern')
    import cython  # noqa: F401
    if not m.__file__.endswith('.so'):
        raise ImportError(f'X17 kernels not compiled: {m.__file__}')
    return m
