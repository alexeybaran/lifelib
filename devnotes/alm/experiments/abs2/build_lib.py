"""Compile loanlib (Cython pure-Python mode + .pxd) into OUTDIR for the running interpreter.

usage: python build_lib.py OUTDIR      (e.g. ~/alm_build/abs2/lib313; put OUTDIR first on sys.path)
OUTDIR/loanlib holds the extension modules engine, behaviour, fused and the plain api.py.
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
mods = ['engine', 'behaviour', 'fused']
exts = [Extension('loanlib.' + m, ['loanlib/%s.py' % m], extra_compile_args=['-O3'])
        for m in mods]
setup(ext_modules=cythonize(exts, language_level=3, annotate=True,
      compiler_directives={'freethreading_compatible': True}))
"""

if __name__ == '__main__':
    out = Path(sys.argv[1]).expanduser().resolve()
    if (out / 'loanlib').exists():
        shutil.rmtree(out / 'loanlib')
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(HERE / 'loanlib', out / 'loanlib',
                    ignore=shutil.ignore_patterns('__pycache__', '*.so', '*.c', '*.html'))
    (out / 'setup.py').write_text(SETUP)
    t = time.perf_counter()
    subprocess.run([sys.executable, 'setup.py', 'build_ext', '--inplace'], cwd=out, check=True,
                   stdout=subprocess.DEVNULL)
    print(f'loanlib build {time.perf_counter() - t:.1f} s in {out}')
