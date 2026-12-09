"""W7: W6's ``wrun.py`` (one timed process) against installed packages (``cenv``): the kernels and
modelx from wheels, the compiled model from W6_BUILD or installed.  Results to
results/$W7_TIMEFILE (default time_nocc.jsonl), with ``cenv.where()`` (files loaded, compilers on PATH).

W6's description follows.

One timed process of the W6 campaign: everything from a fresh interpreter.
usage: python wrun.py FORM KIND N [--tag TAG] [--parts]
FORM K | C | KP | CT; KIND live | ex | cy.

Stages, each timed with perf_counter from the first line of this file (the interpreter's own
start-up is in the external wall the campaign driver measures around the process):
  imports     nenv (modelx, the path library, the native kernels), numpy
  path        ref.setup(n): PathData of run 0, the n-instrument book, strategy, month contexts,
              pools  (N1's set-up)
  arrays      w6alm.path_arrays: kernel PathTab, the forms' arrays (timed by part)
  load        live: build the model from the formula module; ex / cy: import the exported or
              compiled package and attach the References
  fill        the opening book's table (1 thread)
  first       Run[0.0]: item and value(599) (cy: one call, months in order through
              precedents; live, ex: value(t) for t = 0 .. 599, for Python's recursion depth)
  repeat      Run[ratio * liab0] (the same amount, a new item) likewise
Results are read after the timed stages (cash_rep, value of every month) and compared with the
contract (b) reference by digest (bit-equal or not).  RSS (VmRSS, VmHWM) after each stage.
--parts: K, KP: the kernel's counters (timing build: ALM_NATIVE=native_t); CT: the part
counters of tstage (months driven by tstage(t)).
-> one JSON line appended to results/time.jsonl
"""
import time
_T0 = time.perf_counter()
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
_pc = time.perf_counter


def mem():
    d = {}
    for ln in open('/proc/self/status'):
        if ln.startswith(('VmRSS', 'VmHWM')):
            k, v = ln.split(':')
            d[k] = int(v.split()[0]) * 1024
    return d


def main():
    form, kind, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
    tag = sys.argv[sys.argv.index('--tag') + 1] if '--tag' in sys.argv else 'dev'
    parts = '--parts' in sys.argv
    st, rss = {}, {}
    st['start'] = _pc() - _T0
    la = open('/proc/loadavg').read().split()[:3]
    a = _pc()
    if os.environ.get('W7_MODE') == 'dev':     # W6's environment: kernel build dirs, source trees
        sys.path[:0] = [str(HERE.parent / 'w6'), str(HERE)]
        import nenv  # noqa: F401
    else:
        import cenv  # noqa: F401
    import numpy as np
    import ref
    import w6alm
    import check
    from nkern import kbookb
    st['imports'] = _pc() - a
    rss['imports'] = mem()
    sys.setrecursionlimit(100000)
    a = _pc()
    path, spec, S, mis, info = ref.setup(n)
    st['path'] = _pc() - a
    rss['path'] = mem()
    a = _pc()
    pparts = {}
    refs, tb = w6alm.path_arrays(path, spec, S, parts=pparts)
    st['arrays'] = _pc() - a
    rss['arrays'] = mem()
    a = _pc()
    m, refs, tb = check.load(form, kind, n, refs, tb)
    st['load'] = _pc() - a
    rss['load'] = mem()
    a = _pc()
    w6alm.fill(tb, 1)
    st['fill'] = _pc() - a
    rss['fill'] = mem()
    b0 = refs['ratio'] * refs['liab0']
    out_parts = {}
    res = {}
    for name, b in (('first', 0.0), ('repeat', b0)):
        if parts:
            kbookb.cnt_reset()
        a = _pc()
        s = m.Run[b]
        if parts and form == 'CT':
            for t in range(600):
                s.tstage(t)
        elif kind == 'cy':
            s.value(599)
        else:
            for t in range(600):        # live, ex: months in order (Python recursion depth)
                s.value(t)
        st[name] = _pc() - a
        rss[name] = mem()
        if parts:
            d = dict(cnt=[float(x) for x in kbookb.cnt_get()])
            if form in ('K', 'KP'):
                d['kernel'] = s.bk.timers()
            out_parts[name] = d
        res[name] = s
    st['to_repeat_end'] = _pc() - _T0
    # untimed: results and the reference
    import pickle
    R = pickle.load(open(f'/root/alm_build/m2/w6/refb_{n}.pkl', 'rb'))
    rv = np.array([R['months'][t]['value'] for t in range(600)])
    rc = np.array([R['months'][t]['cash_rep'] for t in range(600)])
    eq = {}
    for name, s in res.items():
        v = np.array([s.value(t) for t in range(600)])
        c = np.array([s.cash_rep(t) for t in range(600)])
        eq[name] = dict(value=bool(np.array_equal(v, rv)), cash_rep=bool(np.array_equal(c, rc)),
                        digest=hashlib.sha1(v.tobytes() + c.tobytes()).hexdigest()[:16])
    extra = {}
    if form in ('K', 'KP'):
        extra['kbook_nbytes'] = int(res['first'].bk.nbytes())
    extra['table_bytes'] = int(tb.table_bytes())
    st['end'] = _pc() - _T0             # before the record is written (the driver: start-up = wall - end)
    import w7info
    extra['where'] = w7info.where()
    extra['mode'] = os.environ.get('W7_MODE', 'nocc')
    rec = dict(tag=tag, form=form, kind=kind, n=n, parts_build=parts, loadavg_start=la,
               native=os.environ.get('ALM_NATIVE'), cpus=sorted(os.sched_getaffinity(0)),
               stages=st, path_parts=pparts, rss=rss, parts=out_parts, equal=eq, **extra)
    with open(HERE / 'results' / os.environ.get('W7_TIMEFILE', 'time_nocc.jsonl'), 'a') as f:
        f.write(json.dumps(rec) + '\n')
    print(json.dumps(dict(form=form, kind=kind, n=n, stages={k: round(v, 4) for k, v in st.items()},
                          equal={k: (v['value'], v['cash_rep']) for k, v in eq.items()},
                          hwm=rss['repeat']['VmHWM'])))


if __name__ == '__main__':
    main()
