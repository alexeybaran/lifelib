"""F5: capture a W1 run on another market path with P0's capture script (p0/capture/capture.py),
unchanged.  The script reads path 0 (``m.Path[0]``) and writes OUT/path0 + OUT/run<RUN>; here the
loaded model is wrapped so that ``m.Path[0]`` is ``m.Path[S]`` (Milestone I's G2++ path S, as
bench/parallel.py runs paths 1..N), and OUT is a capture root of its own per path, so OUT/path0
holds path S's market, liabilities and pools.  The harness loads it as any capture root.

usage (environment as p0/capture/capture.py):
  HOME=/root PYTHONPATH=/home/user/alm_build/review-plat1 ALM_BUILD=/root/alm_build/core1 \
  taskset -c 1 /root/.venv-alm/bin/python capture_path.py S RUN [OUT]
OUT default /root/alm_build/m2/capture_p<S>.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'p0' / 'capture'))
S, RUN = int(sys.argv[1]), int(sys.argv[2])
OUT = Path(sys.argv[3] if len(sys.argv) > 3 else f'/root/alm_build/m2/capture_p{S}')
import capture as cp  # noqa: E402


class _Paths:
    def __init__(self, paths, s):
        object.__setattr__(self, '_p', paths)
        object.__setattr__(self, '_s', s)

    def __getitem__(self, i):
        return self._p[self._s if i == 0 else i]

    def __getattr__(self, n):
        return getattr(self._p, n)


class _Model:
    def __init__(self, m, s):
        object.__setattr__(self, '_m', m)
        object.__setattr__(self, 'Path', _Paths(m.Path, s))

    def __getattr__(self, n):
        return getattr(self._m, n)


class _Export:
    def __init__(self, ex):
        self._ex = ex

    def load(self, *a, **k):
        return _Model(self._ex.load(*a, **k), S)

    def __getattr__(self, n):
        return getattr(self._ex, n)


cp.export = _Export(cp.export)
sys.setrecursionlimit(100_000)
OUT.mkdir(parents=True, exist_ok=True)
t0 = time.perf_counter()
sys.argv = ['capture.py', str(RUN), str(OUT)]
cp.main()
note = OUT / f'path_note_run{RUN}.json'
note.write_text(json.dumps(dict(path=S, run=RUN, seconds=time.perf_counter() - t0,
                                how='p0/capture/capture.py with m.Path[0] -> m.Path[S] '
                                    '(p1/f5/capture_path.py); OUT/path0 holds path S')))
print('capture', S, RUN, 'seconds', time.perf_counter() - t0)
