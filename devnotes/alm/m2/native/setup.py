"""Build the native-call kernels in place.  usage (from a copy of this folder):
    ALMCORE_PKG=/root/alm_build/core1/pkg python setup.py build_ext --inplace -q
(NKERN_OPT=-O0: the fast prototyping build)"""
import os
import numpy
from setuptools import setup, Extension
from Cython.Build import cythonize

inc = [os.environ.get('ALMCORE_PKG', '/root/alm_build/core1/pkg'), numpy.get_include(), '.']
exts = [Extension('nkern.' + m, [f'nkern/{m}.pyx'], extra_compile_args=[os.environ.get('NKERN_OPT', '-O3')], include_dirs=inc)
        for m in ('nlegkern', 'caller', 'nstep', 'kbook', 'kreal')]
setup(name='nkern', ext_modules=cythonize(exts, language_level=3, include_path=inc,
                                        compiler_directives={'freethreading_compatible': True}),
      script_args=None)
