"""Compile bondkernel.py (pure-Python-mode Cython) into BUILD/kern<tag>/ for the running interpreter.

usage: python build_kernel.py OUTDIR
"""
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent

SETUP = """
from setuptools import setup, Extension
from Cython.Build import cythonize
ext = Extension('bondkernel', ['bondkernel.py'], extra_compile_args=['-O3'])
setup(ext_modules=cythonize([ext], language_level=3, annotate=True,
      compiler_directives={'freethreading_compatible': True}))
"""

if __name__ == '__main__':
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / 'bondkernel.py', out / 'bondkernel.py')
    (out / 'setup.py').write_text(SETUP)
    t = time.perf_counter()
    subprocess.run([sys.executable, 'setup.py', 'build_ext', '--inplace'], cwd=out, check=True,
                   stdout=subprocess.DEVNULL)
    print(f'kernel build {time.perf_counter() - t:.1f} s in {out}')
