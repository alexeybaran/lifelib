"""Build f9kern beside the nkern build (scratch).  usage:
  cd /root/alm_build/m2/a3/native && ALMCORE_PKG=/root/alm_build/core1/pkg F9_FLAGS='-O3' \
    python <repo>/p1/f9/setup_f9.py build_ext --inplace -q  (after copying f9kern.pyx here)"""
import os
import numpy
from setuptools import setup, Extension
from Cython.Build import cythonize

inc = [os.environ.get('ALMCORE_PKG', '/root/alm_build/core1/pkg'), numpy.get_include(), '.']
name = os.environ.get('F9_NAME', 'f9kern')
flags = os.environ.get('F9_FLAGS', '-O3').split()
setup(name=name, ext_modules=cythonize([Extension(name, [f'{name}.pyx'], extra_compile_args=flags,
                                                  include_dirs=inc)],
                                       language_level=3, include_path=inc), script_args=None)
