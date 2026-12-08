"""PC1 with threads: a locked shared Run Space with a window, read by 4 threads at once.

  python threads_pc1.py export DIR        # exports LockW12_nomx (locked_spaces=['Run'])
  python threads_pc1.py run DIR REF.json  # 4 threads each read months in a different order

Every value read must equal the reference digest (exported, no window, single thread), and the
decision Cell must be solved 51 times in all (never again on a re-read).
"""
import hashlib
import importlib
import json
import random
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def digest(st):
    h = hashlib.sha256()
    for a in st:
        h.update(a.tobytes())
    return h.hexdigest()


def main():
    cmd, d = sys.argv[1], Path(sys.argv[2]).resolve()
    if cmd == 'export':
        import modelx as mx
        import toy
        m = toy.build('LockW12', window=(1, 12))
        mx.export_model(m, d / 'LockW12_nomx', locked_spaces=['Run'])
        m.close()
        return
    ref = json.loads(Path(sys.argv[3]).read_text())['digests']
    sys.path.insert(0, str(d))
    pkg = sys.argv[4] if len(sys.argv) > 4 else 'LockW12_nomx'
    run = importlib.import_module(pkg).mx_model.Run
    # first pass in order on one thread (the decisions must be solved in the reference order)
    for t in range(601):
        run.state(t)
    bad, n = [], [0]
    def worker(seed):
        months = list(range(601))
        random.Random(seed).shuffle(months)
        for t in months[:150]:
            if digest(run.state(t)) != ref[str(t)]:
                bad.append(t)
            n[0] += 1
    ths = [threading.Thread(target=worker, args=(s,)) for s in range(4)]
    for th in ths:
        th.start()
    for th in ths:
        th.join()
    gil = getattr(sys, '_is_gil_enabled', lambda: True)()
    print(json.dumps(dict(pkg=pkg, python=sys.version.split()[0], gil=gil, reads=n[0],
                          mismatches=len(bad), decision_solves=run.ncalls[0],
                          kept_after=len([k for k in run._v_state if k is not None]) if hasattr(run, '_v_state') else None)))


if __name__ == '__main__':
    main()
