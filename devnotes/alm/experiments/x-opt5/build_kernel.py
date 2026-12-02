"""Compile almopt/kernel.py (Cython pure-Python mode) outside the repository:
    python build_kernel.py [dest]      (default ~/alm_build/x-opt5/kernel)
The compiled module is ``almopt_kernel``; almopt.fastev imports it when ALMOPT_KERNEL (or the
default directory) holds it and falls back to the pure-Python kernel otherwise."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEST = Path(sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/alm_build/x-opt5/kernel'))
SETUP = '''
from setuptools import setup, Extension
from Cython.Build import cythonize
setup(name='almopt_kernel', ext_modules=cythonize(
      [Extension('almopt_kernel', ['almopt_kernel.py'], extra_compile_args=['-O3'])],
      language_level=3, compiler_directives=dict(boundscheck=False, wraparound=False,
      cdivision=True, initializedcheck=False, freethreading_compatible=True)), script_args=['build_ext', '--inplace'])
'''

if __name__ == '__main__':
    DEST.mkdir(parents=True, exist_ok=True)
    for f in DEST.glob('almopt_kernel*'):
        f.unlink()
    shutil.copy(HERE / 'almopt' / 'kernel.py', DEST / 'almopt_kernel.py')
    (DEST / 'setup_kernel.py').write_text(SETUP)
    subprocess.check_call([sys.executable, 'setup_kernel.py'], cwd=DEST,
                          stdout=subprocess.DEVNULL)
    (DEST / 'almopt_kernel.py').rename(DEST / 'almopt_kernel.py.src')
    print('built', next(DEST.glob('almopt_kernel*.so')))
