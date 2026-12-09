"""The compiled model's import check (modelx-cython ``abi_stamp``) on the W15 builds:
the GIL build imported by its interpreter and kernel (no error); the free-threaded build imported
by the GIL interpreter; the GIL build imported with W14's kernel (another kreal.pxd).

usage: python check_abi.py  -> results/check_abi.json
"""
import json
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROBE = ("import sys; sys.path.insert(0, {cy!r}); import w15env, nhost; nhost.load(); "
         "import W15_nomx_cy; print('imported', W15_nomx_cy.__file__)")
CASES = (
    ('gil build, its kernel', '/root/.venv-alm/bin/python', '/root/alm_build/m2/w15/b_O3', '/root/alm_build/m2/w15/native'),
    ('free-threaded build, GIL interpreter', '/root/.venv-alm/bin/python', '/root/alm_build/m2/w15/b_O3_ft', '/root/alm_build/m2/w15/native'),
    ('gil build, W14 kernel (other kreal.pxd)', '/root/.venv-alm/bin/python', '/root/alm_build/m2/w15/b_O3', '/root/alm_build/m2/w14/native'),
)


def main():
    out = []
    for name, py, build, native in CASES:
        run = subprocess.run([py, '-c', PROBE.format(cy=build + '/cy')], cwd=HERE, capture_output=True,
                             text=True, env=dict(os.environ, ALM_NATIVE=native))
        last = (run.stdout.strip().splitlines() or [''])[-1] if run.returncode == 0 else \
            run.stderr.strip().splitlines()[-1]
        out.append(dict(case=name, returncode=run.returncode, message=last))
        print(name, '->', run.returncode, last[:300])
    (HERE / 'results' / 'check_abi.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
