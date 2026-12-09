"""W6 build of the native-call kernels (N2's modules plus ``kbookb``, contract (b)).
usage (from a copy of this folder):
    ALMCORE_PKG=/root/alm_build/core1/pkg python setup_w6.py build_ext --inplace -q
W6_TIMING=1 in the environment compiles the timing build (part counters in kbookb)."""
import os
import numpy
from setuptools import setup, Extension
from Cython.Build import cythonize

inc = [os.environ.get('ALMCORE_PKG', '/root/alm_build/core1/pkg'), numpy.get_include(), '.']
macros = [('W6_TIMING', '1')] if os.environ.get('W6_TIMING') == '1' else []
exts = [Extension('nkern.' + m, [f'nkern/{m}.pyx'], extra_compile_args=['-O3'], include_dirs=inc,
                  define_macros=macros)
        for m in ('nlegkern', 'caller', 'nstep', 'kbook', 'kbookb')]
setup(name='nkern', ext_modules=cythonize(exts, language_level=3, include_path=inc),
      script_args=None)
