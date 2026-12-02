"""Compile loanlib (Cython pure-Python mode + .pxd) into OUTDIR for the running interpreter.

usage: python build_lib.py OUTDIR [--modules]   (e.g. ~/alm_build/abs2/lib313; OUTDIR first on
                                                  sys.path)

Default, one compilation unit: engine.py, behaviour.py and fused.py (and their .pxd) are
concatenated into OUTDIR/loanlib/_kernel.py and compiled as one extension; engine / behaviour /
fused in OUTDIR are re-export shims. Cython calls a cdef function cimported from another module
through a function pointer, so the C compiler cannot inline the shared helpers (monthly,
std_cpr, note_rate, ...) into the loops of another module; in one unit it does. Results are
unchanged (no FMA contraction without -march). The sources stay three files and run as plain
Python unbuilt. --modules builds the three modules separately (the first version's build).
"""
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent

SETUP_UNITY = """
from setuptools import setup, Extension
from Cython.Build import cythonize
exts = [Extension('loanlib._kernel', ['loanlib/_kernel.py'], extra_compile_args=['-O3'])]
setup(ext_modules=cythonize(exts, language_level=3, annotate=True,
      compiler_directives={'freethreading_compatible': True}))
"""

SETUP_MODULES = """
from setuptools import setup, Extension
from Cython.Build import cythonize
exts = [Extension('loanlib.' + m, ['loanlib/%s.py' % m], extra_compile_args=['-O3'])
        for m in ('engine', 'behaviour', 'fused')]
setup(ext_modules=cythonize(exts, language_level=3, annotate=True,
      compiler_directives={'freethreading_compatible': True}))
"""

HEAD = '''import cython

if cython.compiled:
    from cython.cimports.libc.math import exp, expm1, log1p
else:
    from math import exp, expm1, log1p
'''
CONSTANTS = ('NI = ', 'SP = ', 'UP = ', 'RC = ', 'BL = ', 'LS = ', 'DF = ', 'MAXLAG = ')
SHIMS = {
    'engine': 'from loanlib._kernel import amortise, frac_table, rate_path, ROWS, MAXLAG  # noqa (build shim)\n',
    'behaviour': 'from loanlib._kernel import cum_path, fill_default, fill_prepay, fill_severity  # noqa\n',
    'fused': 'from loanlib._kernel import project_std  # noqa: F401  (build shim)\n',
}


def body(name, drop_constants=False):
    """A module's code after its import block (docstring and imports dropped)."""
    lines = (HERE / 'loanlib' / f'{name}.py').read_text().splitlines()
    k = max(i for i, x in enumerate(lines)
            if x.startswith(('    from ', 'else:', 'if cython.compiled')))
    out = [x for x in lines[k + 1:] if not (drop_constants and x.startswith(CONSTANTS))]
    return '\n'.join(out) + '\n'


def unity(dst):
    (dst / '_kernel.py').write_text(HEAD + body('engine') + body('behaviour')
                                    + body('fused', drop_constants=True))
    (dst / '_kernel.pxd').write_text(''.join(
        (HERE / 'loanlib' / f'{m}.pxd').read_text() for m in ('engine', 'behaviour', 'fused')))
    for m, shim in SHIMS.items():
        (dst / f'{m}.py').write_text(shim)
        (dst / f'{m}.pxd').unlink()


if __name__ == '__main__':
    out = Path(sys.argv[1]).expanduser().resolve()
    modules = '--modules' in sys.argv
    if (out / 'loanlib').exists():
        shutil.rmtree(out / 'loanlib')
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(HERE / 'loanlib', out / 'loanlib',
                    ignore=shutil.ignore_patterns('__pycache__', '*.so', '*.c', '*.html'))
    if not modules:
        unity(out / 'loanlib')
    (out / 'setup.py').write_text(SETUP_MODULES if modules else SETUP_UNITY)
    t = time.perf_counter()
    subprocess.run([sys.executable, 'setup.py', 'build_ext', '--inplace'], cwd=out, check=True,
                   stdout=subprocess.DEVNULL)
    print(f'loanlib build {time.perf_counter() - t:.1f} s in {out}'
          + (' (separate modules)' if modules else ' (one unit)'))
