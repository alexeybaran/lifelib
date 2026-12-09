"""Stage the kernel distributions ``almcore`` and ``nkern`` as wheel source trees.

usage: python stage.py DEST [--variant NAME]

DEST/almcore: the Milestone I core package ``almcore`` (every pure-Python module) with its two
compiled kernels (``marketlib/context.py`` with ``context.pxd``, ``assetlib/legkern.py``), the
``.pxd`` shipped.  DEST/nkern: the M2 native-call kernels (``m2/native/nkern``: nlegkern, nstep,
kbook, kbookb, kreal, caller) with every ``.pxd`` shipped, and ``nkern/_abi.py``: the sha256 of
each shipped ``.pxd`` (its own and almcore's ``context.pxd``, which they cimport) and one ABI
stamp over all of them.  ``nkern`` requires exactly the ``almcore`` version it was built
against (its ``.pxd`` cimport almcore's ``MarketContext``).

Both setups add the ``freethreading_compatible`` directive (a free-threaded interpreter keeps the
GIL off on import) and build with -O3.  The sources are copied, never edited in place.

Variants (``--variant``), for the demonstrations of what ties a compiled model to a kernel build:
  plainblas  kbook.pyx falls back to the plain order when NumPy's bundled OpenBLAS is not found
             (instead of raising ImportError at import), as kreal.pyx already does
  sig        kbookb.k_mv takes its month as a C long, not an int (a changed C signature)
  layout     KBookB gains a C member (its first, `double w7_pad[64]`) in kbookb.pxd: a changed type size
  nofree     the nkern modules without the freethreading_compatible directive (3.14t: the GIL is
             turned back on when they are imported)
"""
import hashlib
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALM = HERE.parents[3]                 # devnotes/alm
CORE = ALM / 'core'
NKERN = ALM / 'm2' / 'native' / 'nkern'
VERSION = '0.2.0.dev0'

ALMCORE_SETUP = '''from setuptools import setup, find_packages, Extension
from Cython.Build import cythonize
KERNELS = ['almcore/marketlib/context.py', 'almcore/assetlib/legkern.py']
exts = [Extension(m[:-3].replace('/', '.'), [m], extra_compile_args=['-O3']) for m in KERNELS]
setup(name='almcore', version=%(v)r, packages=find_packages(include=['almcore', 'almcore.*']),
      package_data={'': ['*.pxd']}, install_requires=['numpy'], zip_safe=False,
      ext_modules=cythonize(exts, language_level=3, annotate=False,
          compiler_directives=dict(boundscheck=False, wraparound=False, cdivision=True,
                                   initializedcheck=False, freethreading_compatible=True)))
'''

K17_SETUP = '''from setuptools import setup, Extension
from Cython.Build import cythonize
exts = [Extension('k17.vkern', ['k17/vkern.py'], extra_compile_args=['-O3'])]
setup(name='k17', version=%(v)r, packages=['k17'], install_requires=['almcore==%(v)s', 'numpy'],
      zip_safe=False, ext_modules=cythonize(exts, language_level=3, annotate=False, include_path=['.'],
          compiler_directives=dict(boundscheck=False, wraparound=False, cdivision=True,
                                   initializedcheck=False, freethreading_compatible=True)))
'''

NKERN_SETUP = '''from setuptools import setup, Extension
from Cython.Build import cythonize
MODS = ('nlegkern', 'nstep', 'kbook', 'kbookb', 'kreal', 'caller')
exts = [Extension('nkern.' + m, ['nkern/%%s.pyx' %% m], extra_compile_args=['-O3']) for m in MODS]
setup(name='nkern', version=%(v)r, packages=['nkern'], package_data={'nkern': ['*.pxd']},
      install_requires=['almcore==%(v)s', 'numpy'], zip_safe=False,
      ext_modules=cythonize(exts, language_level=3, annotate=False, include_path=['.'],
          compiler_directives=dict(freethreading_compatible=True)))
'''

PLAINBLAS = [
    # kbook: no ImportError when NumPy's OpenBLAS is not where the Linux pip wheel puts it
    ("        raise ImportError('NumPy\\'s bundled OpenBLAS not found')",
     "        return 0      # w7 plainblas: no bundled OpenBLAS (macOS, Windows, conda): plain order"),
    ("    raise ImportError('no cblas ddot in NumPy\\'s OpenBLAS')",
     "    return 0"),
]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def stage_almcore(dest):
    d = dest / 'almcore'
    if d.exists():
        shutil.rmtree(d)
    shutil.copytree(CORE / 'almcore', d / 'almcore',
                    ignore=shutil.ignore_patterns('__pycache__', '*.so', '*.c', '*.html'))
    (d / 'setup.py').write_text(ALMCORE_SETUP % dict(v=VERSION))
    return d


def stage_k17(dest):
    """X17's valuation kernel (``m2/kern17/vkern.py``), which the M2 path set-up imports
    (``m2/valuers.py``): a third compiled module the harness needs."""
    d = dest / 'k17'
    if d.exists():
        shutil.rmtree(d)
    (d / 'k17').mkdir(parents=True)
    shutil.copy(ALM / 'm2' / 'kern17' / 'vkern.py', d / 'k17' / 'vkern.py')
    (d / 'k17' / '__init__.py').write_text('')
    (d / 'setup.py').write_text(K17_SETUP % dict(v=VERSION))
    return d


def stage_nkern(dest, variant=None):
    d = dest / 'nkern'
    if d.exists():
        shutil.rmtree(d)
    shutil.copytree(NKERN, d / 'nkern',
                    ignore=shutil.ignore_patterns('__pycache__', '*.so', '*.c', '*.html'))
    k = d / 'nkern'
    if variant == 'plainblas':
        src = (k / 'kbook.pyx').read_text()
        for a, b in PLAINBLAS:
            assert src.count(a) == 1, a
            src = src.replace(a, b)
        # the two DDOT call sites: a NULL pointer means the plain sequential dot
        a = '    return 0.0 + DDOT(n, x, 1, y, 1)'
        assert src.count(a) == 1
        src = src.replace(a, '    if DDOT == NULL:\n        return _plain_dot(n, x, y)\n' + a)
        a = '    return 0.0 + DDOT(2, a, 1, b, 1)'
        assert src.count(a) == 1
        src = src.replace(a, '    if DDOT == NULL:\n        return _plain_dot(2, a, b)\n' + a)
        a = 'cdef ddot_t DDOT = <ddot_t><size_t>_ddot_address()\n'
        src = src.replace(a, a + '''

cdef inline double _plain_dot(long long n, const double *x, const double *y) noexcept:
    cdef long long i
    cdef double s = 0.0
    for i in range(n):
        s += x[i] * y[i]
    return s
''')
        (k / 'kbook.pyx').write_text(src)
    elif variant == 'sig':
        for f in ('kbookb.pyx', 'kbookb.pxd'):
            src = (k / f).read_text()
            a = 'k_mv(KBookB bk, double key, int t)'
            assert src.count(a) == 1, (f, a)
            src = src.replace(a, 'k_mv(KBookB bk, double key, long t)')
            (k / f).write_text(src)
    elif variant == 'layout':
        src = (k / 'kbookb.pxd').read_text()
        a = 'cdef class KBookB:\n'
        assert src.count(a) == 1
        i = src.index(a) + len(a)
        src = src[:i] + '    cdef double w7_pad[64]\n' + src[i:]
        (k / 'kbookb.pxd').write_text(src)
    elif variant == 'nofree':
        pass                            # the directive is dropped from setup.py below
    elif variant is not None:
        raise SystemExit('unknown variant ' + variant)
    pxds = {p.name: sha(p) for p in sorted(k.glob('*.pxd'))}
    pxds['almcore/marketlib/context.pxd'] = sha(CORE / 'almcore' / 'marketlib' / 'context.pxd')
    abi = hashlib.sha256(''.join(f'{n}={h}\n' for n, h in sorted(pxds.items())).encode()).hexdigest()
    (k / '_abi.py').write_text(
        '"""Written by w7/wheels/stage.py: sha256 of the shipped .pxd files (and of almcore\'s\n'
        'context.pxd, which they cimport).  A model compiled against these kernels records ABI;\n'
        'a different ABI means it must be rebuilt."""\n'
        f'VERSION = {VERSION!r}\nVARIANT = {variant!r}\nPXD = {pxds!r}\nABI = {abi!r}\n')
    setup_py = NKERN_SETUP % dict(v=VERSION)
    if variant == 'nofree':
        a = 'compiler_directives=dict(freethreading_compatible=True)'
        assert setup_py.count(a) == 1
        setup_py = setup_py.replace(a, 'compiler_directives=dict()')
    (d / 'setup.py').write_text(setup_py)
    return d, abi


if __name__ == '__main__':
    dest = Path(sys.argv[1])
    variant = sys.argv[sys.argv.index('--variant') + 1] if '--variant' in sys.argv else None
    dest.mkdir(parents=True, exist_ok=True)
    if variant is None:
        print('staged', stage_almcore(dest))
        print('staged', stage_k17(dest))
    d, abi = stage_nkern(dest, variant)
    print('staged', d, 'ABI', abi[:16], 'variant', variant)
