"""Build the X-COST kernels in place: python setup_ext.py build_ext --inplace (run in a copy)."""
import numpy
from setuptools import setup, Extension
from Cython.Build import cythonize

mods = ['xc_boundary', 'xc_caller', 'xc_bond']
setup(ext_modules=cythonize(
    [Extension(m, [m + '.py'], extra_compile_args=['-O3'], include_dirs=[numpy.get_include()])
     for m in mods],
    compiler_directives={'language_level': 3, 'boundscheck': False, 'wraparound': False,
                         'initializedcheck': False, 'cdivision': True,
                         'freethreading_compatible': True},
    annotate=True))
