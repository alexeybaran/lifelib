"""Compile vkern.py (Cython pure-Python mode) into /root/alm_build/m2/a2/kern17/k17/.
usage: /root/.venv-alm/bin/python build.py"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEST = Path(os.environ.get('ALM_KERN17', '/root/alm_build/m2/a2/kern17'))
CORE = os.environ.get('ALMCORE_PATH', '/root/alm_build/core1/pkg')
SETUP = '''
import numpy
from setuptools import setup, Extension
from Cython.Build import cythonize
inc = [%r, numpy.get_include()]
exts = [Extension('k17.vkern', ['k17/vkern.py'], extra_compile_args=['-O3'], include_dirs=inc)]
setup(name='k17', ext_modules=cythonize(exts, language_level=3, include_path=inc,
      compiler_directives=dict(boundscheck=False, wraparound=False, cdivision=True,
                               initializedcheck=False, freethreading_compatible=True)),
      script_args=['build_ext', '--inplace', '-q'])
'''


def main():
    if DEST.exists():
        shutil.rmtree(DEST)
    (DEST / 'k17').mkdir(parents=True)
    shutil.copy(HERE / 'vkern.py', DEST / 'k17' / 'vkern.py')
    (DEST / 'k17' / '__init__.py').write_text('')
    (DEST / 'setup_k17.py').write_text(SETUP % CORE)
    subprocess.check_call([sys.executable, 'setup_k17.py'], cwd=DEST)
    (DEST / 'k17' / 'vkern.py').rename(DEST / 'k17' / 'vkern.py.src')
    print([p.name for p in (DEST / 'k17').iterdir()])


if __name__ == '__main__':
    main()
