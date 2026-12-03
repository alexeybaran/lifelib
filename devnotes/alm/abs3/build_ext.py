"""Build what ABS-3 needs for the running interpreter, outside the repository, each build named
by a hash of its sources (``abs3_path``): the core's kernels and ABS-2's loan library.

usage: python build_ext.py          (3.13 -> *-313-*, 3.14t -> *-314t-*)"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ['ABS3_PURE'] = '1'          # import abs3_path without a build present
import abs3_path as AP  # noqa: E402


def main():
    core = AP.core_dir()
    if not (core / 'pkg' / 'almcore').is_dir():
        subprocess.check_call([sys.executable, str(AP.CORE / 'build_ext.py'), str(core / 'pkg')],
                              cwd=AP.CORE)
    print('core kernels', core)
    lib = AP.loanlib_dir()
    if not (lib / 'loanlib').is_dir():
        subprocess.check_call([sys.executable, str(AP.ABS2 / 'build_lib.py'), str(lib)], cwd=AP.ABS2)
    print('loanlib', lib)


if __name__ == '__main__':
    main()
