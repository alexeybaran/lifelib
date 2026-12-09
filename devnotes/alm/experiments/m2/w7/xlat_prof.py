"""Candidate 6: profile the translation step of the lite liability build (N3's ``liab_clangO0``
inputs: the exported lite model with horizon, its sample and spec), trace included, no C compile.

usage: python xlat_prof.py WORKDIR OUT.prof [--no-profile | --sample] [--keep-children]
WORKDIR holds ``model`` (the export), sample.py, spec.py and the input CSV files (copied from
/root/alm_build/m2/n3/b/liab_clangO0 by xlat.sh).  Runs ``modelx_cython model --sample sample.py
--spec spec.py --translate-only`` in this process (MX2CY_IN_PROCESS=1), in a thread with a
256 MB stack as dv01_sec/compiled.py does, under cProfile; the compiler's phase lines go to the
log.  modelx-cython is the one on PYTHONPATH.  The profile excludes the trace (``run_sample`` runs
with the profiler disabled: cProfile and the compiler's tracer would both watch the sample run);
the trace's time is the compiler's own 'phase trace' line.  cProfile's cumulative times proved
unreliable here (callers with 0 calls); ``--sample`` instead samples the translating thread's stack
every 2 ms (sys._current_frames) and writes OUT.json: for every modelx-cython function, the share of
samples with it on the stack (inclusive) and on top among modelx-cython frames (self, libcst and
other libraries included), by phase.
"""
import cProfile
import logging
import os
import sys
import threading
import time

work, out = sys.argv[1], sys.argv[2]
profile = '--no-profile' not in sys.argv and '--sample' not in sys.argv
sampling = '--sample' in sys.argv
keep = '--keep-children' in sys.argv     # experiment: syntax.kept_children() around the whole run
os.environ['MX2CY_IN_PROCESS'] = '1'
os.chdir(work)
sys.path.insert(0, work)
sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
logging.basicConfig(level=logging.INFO, stream=sys.stderr)
from modelx_cython import cli  # noqa: E402

res = {}


def task():
    argv = ['model', '--sample', 'sample.py', '--spec', 'spec.py', '--translate-only', '--log-level', 'INFO']
    prof = cProfile.Profile() if profile else None
    a = time.perf_counter()
    if prof:
        original = cli.run_sample

        def run_sample(*a, **k):
            prof.disable()
            try:
                return original(*a, **k)
            finally:
                prof.enable()
        cli.run_sample = run_sample
        prof.enable()
    try:
        if keep:
            from modelx_cython.syntax import kept_children
            with kept_children():
                res['rc'] = cli.main(argv, sys.stdout, sys.stderr)
        else:
            res['rc'] = cli.main(argv, sys.stdout, sys.stderr)
    finally:
        if prof:
            prof.disable()
            prof.dump_stats(out)
        res['seconds'] = time.perf_counter() - a


samples = []
phase = ['before trace']


def sampler(ident):
    while ident[0] is None:
        time.sleep(0.001)
    while not done:
        f = sys._current_frames().get(ident[0])
        stack = []
        while f is not None:
            c = f.f_code
            if 'modelx_cython' in c.co_filename:
                stack.append(f"{c.co_filename.rsplit('modelx_cython/', 1)[1]}:{c.co_firstlineno}:{c.co_name}")
            f = f.f_back
        samples.append((phase[0], stack))
        time.sleep(0.002)


class PhaseLog(logging.Handler):
    def emit(self, record):
        msg = record.getMessage()
        if msg.startswith('phase '):
            phase[0] = 'after ' + msg.split(':')[0][6:]


done = False
logging.getLogger('modelx_cython.cli').addHandler(PhaseLog())
t = threading.Thread(target=task)
ident = [None]
if sampling:
    st = threading.Thread(target=sampler, args=(ident,), daemon=True)
    st.start()
t.start()
ident[0] = t.ident
t.join()
done = True
res['VmHWM_MB'] = [int(ln.split()[1]) // 1024 for ln in open('/proc/self/status') if ln.startswith('VmHWM')][0]
print('translate-only', res)
if sampling:
    import collections
    import json
    NEXT = {'before trace': 'trace', 'after trace': 'parse and build', 'after parse and build': 'usage analysis',
            'after usage analysis': 'transform', 'after transform': 'cache entries',
            'after cache entries': 'formula passes', 'after formula passes': 'setup', 'after setup': 'end'}
    incl = collections.Counter()
    top = collections.Counter()
    per_phase = collections.Counter()
    for ph, stack in samples:
        ph = NEXT.get(ph, ph)
        per_phase[ph] += 1
        for fn in set(stack):
            incl[(ph, fn)] += 1
        if stack:
            top[(ph, stack[0])] += 1
    n = len(samples)
    rep = dict(samples=n, seconds=res.get('seconds'), per_phase=dict(per_phase),
               inclusive=[(ph, fn, c / n) for (ph, fn), c in incl.most_common(150)],
               top=[(ph, fn, c / n) for (ph, fn), c in top.most_common(80)])
    with open(out, 'w') as f:
        json.dump(rep, f, indent=0)
