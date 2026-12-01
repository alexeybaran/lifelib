"""Compile marketlib.context and the asset kernel (pure-Python-mode Cython) into a build
directory outside the repository; put that directory first on sys.path to use them.

    python build_ext.py [BUILD_DIR]      (default ~/alm_build/x-mkt/ext)

The build directory receives a copy of the packages (sources + extension modules), so the
uncompiled sources in this folder are untouched and remain importable on their own.
"""
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKGS = ('marketlib', 'scenariolib')
EXT = ['marketlib/context.py', 'assetkern.py']


def build(dest):
    dest = Path(dest).expanduser().resolve()
    dest.mkdir(parents=True, exist_ok=True)
    for p in PKGS:
        shutil.rmtree(dest / p, ignore_errors=True)
        shutil.copytree(HERE / p, dest / p, ignore=shutil.ignore_patterns('__pycache__', '*.so', '*.c'))
    for f in ('assetkern.py', 'assetkern.pxd'):
        if (HERE / f).exists():
            shutil.copy(HERE / f, dest / f)
    from Cython.Build import cythonize
    from setuptools import Distribution, Extension
    import numpy
    cwd = os.getcwd()
    os.chdir(dest)
    try:
        exts = [Extension(e[:-3].replace('/', '.'), [e], include_dirs=[numpy.get_include()],
                          extra_compile_args=['-O3'])
                for e in EXT if (dest / e).exists()]
        mods = cythonize(exts, compiler_directives={'language_level': 3}, annotate=True,
                         include_path=[str(dest)])
        dist = Distribution({'ext_modules': mods})
        cmd = dist.get_command_obj('build_ext')
        cmd.inplace = True
        cmd.ensure_finalized()
        cmd.run()
    finally:
        os.chdir(cwd)
    return dest


if __name__ == '__main__':
    print(build(sys.argv[1] if len(sys.argv) > 1 else '~/alm_build/x-mkt/ext'))
