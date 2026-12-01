"""Compile bpkernel.py (pure-Python-mode Cython) into OUT (argv[1]); default flags, no -march, no fast-math."""
import os, shutil, sys, pathlib
from setuptools import setup, Extension
from Cython.Build import cythonize
import numpy as np
HERE = pathlib.Path(__file__).resolve().parent
out = pathlib.Path(sys.argv[1]).resolve(); out.mkdir(parents=True, exist_ok=True)
shutil.copy(HERE / "bpkernel.py", out / "bpkernel.py")
os.chdir(out)
ext = Extension("bpkernel", ["bpkernel.py"], include_dirs=[np.get_include()])
setup(name="bpkernel", ext_modules=cythonize([ext], annotate=True, language_level=3,
      compiler_directives=dict(boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False)),
      script_args=["build_ext", "--inplace"])
os.remove(out / "bpkernel.py")  # keep only the extension, so imports cannot fall back to Python
