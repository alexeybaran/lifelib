"""The liability collect's sums for any number of collect workers: the compiled liability
(base and its three stresses, ``Valuation.collect(-1, 1, shock).sum``: pv and cf[0..599]) with
1, 2 and 4 workers, threads on free-threaded Python, against W14's one-worker GIL build.

usage: python liab_det.py dump BUILD WORKERS OUT.json   (one process per build and count)
       python liab_det.py cmp DUMP...                   (-> results/liab_det.json; the first is the reference)
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def dump(build, workers, out):
    import w15env  # noqa: F401
    import w0path
    m = w0path.load_sec(build, w0path.BOOKS[14])
    m._mx_collect_workers = workers
    res = dict(build=build, workers=workers, python=sys.version,
               gil_enabled=getattr(sys, '_is_gil_enabled', lambda: True)())
    for s in (-1, 0, 1, 2):
        a = time.perf_counter()
        r = m.Valuation.collect(-1, 1, s).sum
        res[str(s)] = dict(pv=float(r.pv).hex(), cf=[float(r.cf[k]).hex() for k in range(600)],
                           seconds=time.perf_counter() - a)
    Path(out).write_text(json.dumps(res))


def cmp(files):
    rows = [json.loads(Path(f).read_text()) for f in files]
    ref = rows[0]
    out = []
    for f, r in zip(files, rows):
        diff = {s: sum(a != b for a, b in zip(r[s]['cf'], ref[s]['cf'])) + (r[s]['pv'] != ref[s]['pv'])
                for s in ('-1', '0', '1', '2')}
        out.append(dict(file=Path(f).name, build=r['build'], workers=r['workers'],
                        gil_enabled=r['gil_enabled'], python=r['python'].split()[0],
                        values_differing=diff, equal=not any(diff.values()),
                        seconds={s: r[s]['seconds'] for s in ('-1', '0', '1', '2')}))
    (HERE / 'results' / 'liab_det.json').write_text(json.dumps(out, indent=1))
    for o in out:
        print(o['file'], o['workers'], o['gil_enabled'], o['equal'], o['values_differing'])


if __name__ == '__main__':
    if sys.argv[1] == 'dump':
        dump(sys.argv[2], int(sys.argv[3]), sys.argv[4])
    else:
        cmp(sys.argv[2:])
