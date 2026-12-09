"""The plain step's loop (``m2/step.py``, Milestone I's funding sale, decisions replayed from the
capture) on the same capture, for comparison with the kernel-held book: one process, the
contexts built before the clock, the emitted month dropped (P.emit returns None).

usage: python time_step.py RUN [--tag TAG]      -> results/timing_step.jsonl
"""
import json, sys, time
from pathlib import Path

import wenv  # noqa: F401
import wtape
import step as st

HERE = Path(__file__).resolve().parent


def main(run, tag):
    path, spec, S, P, strat = wtape.setup(run, 'replay', 5000)
    months = list(path.cap.months)
    mis = [path.month_inputs(t, spec) for t in months]
    P.emit = lambda M: None
    c0, v = st.opening_carry(path, spec, P)
    a = time.perf_counter()
    carry, _, _ = st.run_loop(c0, mis, P, strat, keep=lambda t, em: None)
    w = time.perf_counter() - a
    with open(HERE / 'results' / 'timing_step.jsonl', 'a') as f:
        f.write(json.dumps(dict(run=str(run), tag=tag, loop_s=w)) + '\n')
    print(run, tag, 'step loop %.3f s' % w)


if __name__ == '__main__':
    a = sys.argv[1:]
    run = int(a[0]) if a[0].isdigit() else a[0]
    main(run, a[a.index('--tag') + 1] if '--tag' in a else 'dev')
