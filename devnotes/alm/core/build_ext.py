"""Build the compiled almcore copy outside the repository (~/alm_build/core1/pkg).

The package is copied, and its kernels (marketlib/context.py with context.pxd,
assetlib/legkern.py) are cythonized and compiled in place in the copy, so that one
distribution holds every kernel type (ARCHITECTURE 6: types crossing the boundary must come
from one installed distribution).  usage: python build_ext.py [dest]"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEST = Path(sys.argv[1] if len(sys.argv) > 1 else
            os.path.join(os.path.expanduser(os.environ.get('ALM_BUILD', '~/alm_build/core1')), 'pkg'))
KERNELS = ['almcore/marketlib/context.py', 'almcore/assetlib/legkern.py']

SETUP = '''
from setuptools import setup, Extension
from Cython.Build import cythonize
import numpy
mods = %r
exts = [Extension(m[:-3].replace('/', '.'), [m], extra_compile_args=['-O3'])
        for m in mods]
setup(name='almcore_kernels', ext_modules=cythonize(exts, language_level=3,
      compiler_directives=dict(boundscheck=False, wraparound=False, cdivision=True,
                               initializedcheck=False, freethreading_compatible=True),
      annotate=False),
      include_dirs=[numpy.get_include()], script_args=['build_ext', '--inplace'])
'''


def main():
    if (DEST / 'almcore').exists():
        shutil.rmtree(DEST / 'almcore')
    DEST.mkdir(parents=True, exist_ok=True)
    shutil.copytree(HERE / 'almcore', DEST / 'almcore',
                    ignore=shutil.ignore_patterns('__pycache__', '*.so', '*.c'))
    (DEST / 'setup_kernels.py').write_text(SETUP % KERNELS)
    (DEST / 'SOURCE.txt').write_text(str(HERE))
    subprocess.check_call([sys.executable, 'setup_kernels.py'], cwd=DEST)
    for k in KERNELS:
        so = list((DEST / Path(k).parent).glob(Path(k).stem + '.*.so'))
        assert so, k
        (DEST / k).rename(DEST / (k + '.src'))   # the .so must win over the .py
        print('built', so[0])
    # every other module of the copy is a link to the source, so that editing a pure-Python
    # module needs no rebuild (only the kernels are compiled)
    for f in (DEST / 'almcore').rglob('*.py'):
        rel = f.relative_to(DEST)
        if str(rel) in KERNELS:
            continue
        f.unlink()
        f.symlink_to(HERE / rel)


if __name__ == '__main__':
    main()
