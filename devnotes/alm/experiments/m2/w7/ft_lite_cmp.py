"""Candidate 4: the size of the 4-worker differences of the lite liability collect on 3.14t.
usage: PYTHON ft_lite_cmp.py BUILD BOOK  -> one JSON line on stdout and in results/ft_lite_cmp.jsonl.
Runs Valuation.collect(-1, 1, -1) in fresh child processes (a collect result is cached per
arguments in a process): one with 1 worker, then 3 with 4 workers; reports, for each 4-worker run,
the number of the 601 values (sum.pv and sum.cf[0..599]) that differ from the 1-worker run and the
largest relative difference."""
import json
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent


def child(build, book, workers):
    import importlib
    import lock_run
    sys.path.append(str(build))
    m = importlib.import_module('model_cy').mx_model
    m.path = (build if book == 'own' else Path(book)) / 'model'
    for t in lock_run.TABLES:
        if hasattr(m.Data, t):
            getattr(m.Data, t)()
    m.ESG.param_table()
    m.ESG.curve_knots()
    m._mx_collect_workers = workers
    s = m.Valuation.collect(-1, 1, -1).sum
    print(json.dumps([x.hex() for x in [s.pv] + [s.cf[k] for k in sorted(s.cf)]]))


def run(build, book, workers):
    done = subprocess.run([sys.executable, __file__, build, book, str(workers)], capture_output=True, text=True,
                          check=True)
    return [float.fromhex(x) for x in json.loads(done.stdout.strip().splitlines()[-1])]


if __name__ == '__main__':
    if len(sys.argv) > 3:
        sys.setrecursionlimit(20_000)
        threading.stack_size(268_435_455)
        th = threading.Thread(target=child, args=(Path(sys.argv[1]).resolve(), sys.argv[2], int(sys.argv[3])))
        th.start()
        th.join()
        sys.exit(0)
    build, book = sys.argv[1], sys.argv[2]
    base = run(build, book, 1)
    out = dict(build=Path(build).name, book=Path(book).name, python=sys.version.split()[0],
               gil=getattr(sys, '_is_gil_enabled', lambda: True)(), runs=[])
    for _ in range(3):
        v = run(build, book, 4)
        rel = [abs(a - b) / abs(b) if b else abs(a - b) for a, b in zip(v, base)]
        out['runs'].append(dict(max_rel=max(rel), n_differ=sum(a != b for a, b in zip(v, base)), n=len(v)))
    with open(HERE / 'results' / 'ft_lite_cmp.jsonl', 'a') as f:
        f.write(json.dumps(out) + '\n')
    print(json.dumps(out))
