"""Package a compiled modelx-cython model (a ``<name>_cy`` package directory) as a wheel, and
optionally its exported pure-Python twin as a pure wheel.

usage: python model_wheel.py PKGDIR DIST NAME [--pure]
  PKGDIR  the package directory (e.g. .../cy/W6K_nomx_cy, or the exported .../W6K_nomx)
  NAME    distribution name (e.g. w6k-model)
The compiled wheel is tagged for the building interpreter (cpXY-cpXY-<platform>), like any
extension wheel; it requires the kernel distribution and version recorded in the package's
``_w7_kernels.json`` (``nkern==<version>``) when there is one.  C sources are left out.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

SETUP = '''from setuptools import setup
from setuptools.dist import Distribution


class Binary(Distribution):
    def has_ext_modules(self):
        return %(binary)r


setup(name=%(name)r, version=%(version)r, packages=[%(pkg)r], include_package_data=False,
      package_data={%(pkg)r: ['*.so', '*.pxd', '*.json', '_mx_pickled', '*.py']},
      install_requires=%(req)r, zip_safe=False, distclass=Binary)
'''


def main(pkgdir, dist, name, pure=False):
    pkgdir = Path(pkgdir).resolve()
    stage = Path(dist).resolve() / ('stage_' + name)
    if stage.exists():
        shutil.rmtree(stage)
    shutil.copytree(pkgdir, stage / pkgdir.name,
                    ignore=shutil.ignore_patterns('__pycache__', '*.c', '*.html', 'build'))
    req = []
    k = pkgdir / '_w7_kernels.json'
    if k.exists():
        req.append('nkern==' + json.loads(k.read_text())['nkern'])
    (stage / 'setup.py').write_text(SETUP % dict(name=name, version='0.1.0', pkg=pkgdir.name,
                                                 req=req, binary=not pure))
    subprocess.check_call([sys.executable, 'setup.py', '-q', 'bdist_wheel', '-d', str(Path(dist).resolve())],
                          cwd=stage, stdout=subprocess.DEVNULL)
    print(sorted(p.name for p in Path(dist).glob(name.replace('-', '_') + '-*.whl')))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3], '--pure' in sys.argv)
