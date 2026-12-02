"""What an inner-loop policy costs: the 49 recorded annual decisions of a projection
(record_seq.py) are one trial; ``trials`` trials with the opening amount scaled by
b in [0.9, 1.1] (book and cash scaled), as a funding search would run them.  Each policy
(optimiser everywhere, rule everywhere, optimiser at the first decision of each trial) in each
reproducibility setting (exact, fast); fresh process per configuration.  The nine-path cost is
9 x the measured trials.
Fast = update in place from the previous basis (with column pricing when K0 > 0).
Usage: bench_policy.py N M POLICY REPRO [trials] [K0]"""
import os
import pickle
import sys
import time
from dataclasses import replace

from common import emit, rss_mb
import numpy as np

from almopt import xmandate as xm
from almopt.policy import InnerLoop

N, M, POLICY, REPRO = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
TRIALS = int(sys.argv[5]) if len(sys.argv) > 5 else 10
K0 = int(sys.argv[6]) if len(sys.argv) > 6 else 0
with open(os.path.expanduser(f'~/alm_build/x-opt4/seq_{N}_{M}.pkl'), 'rb') as f:
    rec = pickle.load(f)['decisions']
md = xm.default_mandate()
bs = np.linspace(0.9, 1.1, TRIALS)


def scaled(d, b):
    st = d['state']
    return replace(st, q=st.q * b, free=st.free * b, cash=st.cash * b), d['cands'], d['liab'], d['mkt']


kw = dict(reproducibility=REPRO, pricing=K0)
# fast: one Decider per decision index -- the k-th decision of trial t updates from the k-th
# decision of trial t-1 (same date, same pool: the funding-trial pattern)
loops = {}
t0 = time.perf_counter()
per_trial, methods = [], {}
for trial, b in enumerate(bs):
    ts = time.perf_counter()
    for k, d in enumerate(rec):
        key = k if REPRO == 'fast' else 0
        loop = loops.get(key)
        if loop is None:
            loop = loops[key] = InnerLoop(md, POLICY, **kw)
        p = loop.decide(*scaled(d, b), trial=trial, k=k)
        methods[p.method] = methods.get(p.method, 0) + 1
    per_trial.append(time.perf_counter() - ts)
total = time.perf_counter() - t0
emit('policy.jsonl', dict(N=N, M=M, policy=POLICY, reproducibility=REPRO, k0=K0, trials=TRIALS,
                          decisions_per_trial=len(rec), methods=methods,
                          trial_s=dict(first=per_trial[0], median=float(np.median(per_trial)),
                                       mean=float(np.mean(per_trial))),
                          nine_path_s=9 * float(np.sum(per_trial)), peak_rss_mb=rss_mb()))
