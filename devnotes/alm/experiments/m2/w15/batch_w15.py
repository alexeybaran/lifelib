import time
_T_ENTRY = time.time()
_P_ENTRY = time.perf_counter()
"""W15 batch (W14's ``batch_w14.py`` on the W15 model and kernel): the three valuation workloads
in ONE process on the compiled W15 model (``W15_BUILD``; ``W15_SCEN=w14`` builds the markets as
W14 did, for comparison).

usage: python batch_w15.py WL N [--nth K] [--only ID] [--warm] [--tag TAG] [--save]
  WL  A   capital at one date: BEL (the funding-trial solve) under the base scenario and five
          capital stresses (ir_up, ir_down, spread, fx, lapse_up) at t0;
      B   forward balance sheet: one outer run (path 0) and BELs at v = 12, 60, 120 under the
          base and two stresses (spread, fx), each starting from the outer state at v;
      C   outer scenarios: the captured paths 0, 1, 2 and generated array scenarios (W14_GEN,
          default 2), each an outer run with workload B at v = 60, 120;
  N   instruments (100 or 5000); --nth K: opening-fill threads (default 1; 0 = lazy);
  --only ID: one valuation (and what it needs: its book, the outer run) -- the "alone" check;
  --warm: the solve of a stress starts from the base's BEL scaled (a warm start of the bracket;
  the default is f10's cold start at the liability PV, or at v_start for a forward valuation).
Environment: W15_BUILD (compiled model; default /root/alm_build/m2/w15/b_O3), W15_REUSE (1: a
stress fills its value table from its base's, registry key ``reuse``; default 1), W14_RELEASE (1: release path and run
items after use, default 1), W14_MAXTR (solve trial budget, default 16), OUT (jsonl).

Every trial is a new item Run[p, b], released after reading.  A forward valuation's trial scales
the outer state at v by b / v_start (``w14alm``).  Seconds and resident memory around each part.
-> results/batch.jsonl (one line per process with --save; one record per valuation inside)
"""
import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import os  # noqa: E402
import resource  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

_pc = time.perf_counter
PP = {}
a = _pc()
import w15env  # noqa: E402
import numpy as np  # noqa: E402
PP['import_core'] = _pc() - a
HERE = w15env.HERE
BUILD = Path(os.environ.get('W15_BUILD', '/root/alm_build/m2/w15/b_O3'))
CAPS = {0: None, 1: '/root/alm_build/m2/capture_p1', 2: '/root/alm_build/m2/capture_p2'}
RELEASE = os.environ.get('W14_RELEASE', '1') == '1'
MAXTR = int(os.environ.get('W14_MAXTR', '16'))
NGEN = int(os.environ.get('W14_GEN', '2'))
TRIM = os.environ.get('W14_TRIM', '0') == '1'      # malloc_trim(0) after each release
REUSE = os.environ.get('W15_REUSE', '1') == '1'    # fill from the base table (registry 'reuse')
F10_X = 545879.0668731803
_PAGE = os.sysconf('SC_PAGE_SIZE')
A_STRESSES = ('base', 'ir_up', 'ir_down', 'spread', 'fx', 'lapse_up')
B_DATES = (12, 60, 120)
C_DATES = (60, 120)
FWD_STRESSES = ('base', 'spread', 'fx')


def rss():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * _PAGE


# ------------------------------------------------------------------ plans

def plan(wl, n):
    """(inputs, books, steps).  A step: ('outer', p) an outer run Run[p, 0.0] kept for forward
    valuations, or ('val', id, p, stress, v, base_id) a valuation (BEL solve) on path item p."""
    inputs, books, steps = {}, {}, []
    if wl == 'A':
        books[0] = dict(capture=None, run=0, n=n, T=600)
        for i, s in enumerate(A_STRESSES):
            if s == 'base':
                e = dict(book=0, liab='sec14s')
            elif s == 'lapse_up':
                e = dict(share=0, lshock=2)
            else:
                e = dict(book=0, liab='sec14s', scen=dict(stress=s, v_from=0), reuse=0)
                if s in ('ir_up', 'ir_down'):
                    e['lshock'] = {'ir_up': 0, 'ir_down': 1}[s]
            inputs[i] = e
            steps.append(('val', f'A:{s}', i, s, 0, 'A:base'))
        return inputs, books, steps
    if wl == 'F':                                # f10's base on the captured liability feed
        books[0] = dict(capture=None, run=0, n=n, T=600)
        inputs[0] = dict(book=0, liab='cap')
        steps.append(('val', 'F:cap', 0, 'base', 0, 'F:cap'))
        return inputs, books, steps
    if wl == 'B':
        books[0] = dict(capture=None, run=0, n=n, T=600)
        outers = [(0, 0, 'sec14s', None, 'captured path 0')]
        dates = B_DATES
    elif wl == 'C':
        outers = []
        for k in (0, 1, 2):
            books[k] = dict(capture=CAPS[k], run=0, n=n, T=600)
            outers.append((k, k, 'cap', None, f'captured path {k}'))
        for g in range(NGEN):
            outers.append((3 + g, 0, 'cap', dict(gen=dict(seed=1 + g)),
                           f'generated stand-in seed {1 + g} on book 0'))
        dates = C_DATES
    else:
        raise ValueError(wl)
    key = 100
    for o, k, liab, scen, label in outers:
        inputs[o] = dict(book=k, liab=liab, label=label)
        if scen is not None:
            inputs[o]['scen'] = scen
        steps.append(('outer', o))
        for v in dates:
            for s in FWD_STRESSES:
                if s == 'base':
                    e = dict(share=o, start=(o, 0.0, v))
                else:
                    e = dict(book=k, liab=liab, scen=dict(stress=s, v_from=v, on=o),
                             start=(o, 0.0, v), reuse=o)
                inputs[key] = e
                steps.append(('val', f'{wl}:o{o}:v{v}:{s}', key, s, v, f'{wl}:o{o}:v{v}:base'))
                key += 1
        steps.append(('release_outer', o))
    return inputs, books, steps


def only(steps, vid):
    """The steps one valuation needs: its outer run (forward), then the valuation."""
    out = []
    for st in steps:
        if st[0] == 'val' and st[1] == vid:
            p = vid.split(':')
            if len(p) > 2:                       # forward: o<k>
                out.insert(0, ('outer', int(p[1][1:])))
            out.append(st)
            return out
    raise KeyError(vid)


# ------------------------------------------------------------------ the solve

def summarise(path, b, cbc, crep, end_value, v0, dot2):
    """f3's trials.summarise (frameworks/bermuda/model) over months v0 .. 599 of a run."""
    tol = 1e-9 * float(b)
    first_fail, peak, minliq, defl = -1, 0.0, math.inf, 1.0
    for i, t in enumerate(range(v0, v0 + len(crep))):
        c = cbc[i]
        f = path.fxv[t]
        rep = crep[i]
        sf = dot2(max(0.0, -c[0]), max(0.0, -c[1]), float(f[0]), float(f[1]))
        peak = max(peak, sf)
        minliq = min(minliq, rep)
        if first_fail < 0 and sf > tol:
            first_fail = t
        defl = defl / float(path.acc[t][0])
    feasible = first_fail < 0 and end_value >= -tol
    if first_fail < 0 and not feasible:
        first_fail = v0 + len(crep)
    digest = hashlib.sha1(np.asarray(crep, dtype=float).tobytes()).hexdigest()[:16]
    return dict(b=float(b), feasible=bool(feasible), first_fail=int(first_fail),
                peak_shortfall=float(peak), min_liquidity=float(minliq), end_value=end_value,
                end_liability=0.0, residual=end_value * defl, sale_months=0.0, digest=digest)


class Ctx:
    """The process: the compiled model, the solver, the registries."""

    def __init__(self, wl, n, nth, warm):
        a = _pc()
        import modelx  # noqa: F401
        PP['import_modelx'] = _pc() - a
        a = _pc()
        sys.path.insert(0, str(HERE.parent / 'p1' / 'f3'))
        import trials as T3
        self.F = T3._fws()
        PP['import_solver'] = _pc() - a
        a = _pc()
        import w15alm as w14alm
        import w15path as w14path
        self.w14alm, self.w14path = w14alm, w14path
        self.kr = w14path.kernel()
        from nkern import kbook
        self.dot2 = kbook.dot2
        PP['kernel'] = _pc() - a
        a = _pc()
        sys.path.insert(0, str(BUILD / 'cy'))
        import W15_nomx_cy as W14_nomx_cy
        self.m = W14_nomx_cy.mx_model
        PP['compiled_model'] = _pc() - a
        self.wl, self.n, self.nth, self.warm = wl, n, nth, warm
        self.bel = {}
        self.brec = {}
        self.alive = set()

    def attach(self, inputs, books):
        self.inputs, self.books = inputs, books
        self.w14alm.attach(self.m, inputs, books)

    def book(self, k, first_path):
        if k in self.brec:
            return
        r0, a = rss(), _pc()
        bd = self.m.Book[k].shared
        self.brec[k] = dict(seconds=_pc() - a, rss_delta=rss() - r0, parts=dict(bd.parts),
                            bytes=bd.bytes(), nrow=bd.nrow, first_path=first_path)

    def path_item(self, p, rec, fill_from=-1):
        e = self.inputs[p]
        if 'share' not in e:
            self.book(e['book'], p)
        r0, a = rss(), _pc()
        P = self.m.Path[p]
        rec['path_item_s'] = _pc() - a
        rec['path_rss'] = rss() - r0
        rec['path_parts'] = dict(e.get('parts', {}))
        rec['path_mem'] = dict(e.get('mem', {}))
        self.alive.add(p)
        r0, a = rss(), _pc()
        if 'share' in e or self.nth <= 0:
            rec['fill_rows'] = 0
        else:
            q = e.get('reuse')
            base = self.m.Path[q].tb if REUSE and q is not None and q in self.alive else None
            rec['fill_rows'] = self.kr.fill_open(P.tb, self.nth, fill_from, base)
            rec['fill_copied'], rec['fill_conv'] = P.tb.n_copied, P.tb.n_conv
        rec['fill_s'] = _pc() - a
        rec['fill_rss'] = rss() - r0
        a = _pc()
        P.liab_pv()
        P.pay_vec()
        rec['liab_s'] = _pc() - a
        rec['liab_pv'] = float(P.liab_pv())
        return P

    def solve(self, p, P, b0, rec):
        m, kr = self.m, self.kr
        v0 = int(P.v0)
        path = self.inputs[p]['path_obj']
        tb = P.tb
        recs = []

        def trial(b):
            t0 = _pc()
            tv0 = tb.t_val
            s = m.Run[p, float(b)]
            t1 = _pc()
            v599 = s.value(599)
            t2 = _pc()
            cbc = [(s.cash(0, t), s.cash(1, t)) for t in range(v0, 600)]
            crep = [s.cash_rep(t) for t in range(v0, 600)]
            sm = summarise(path, b, cbc, crep, v599, v0, self.dot2)
            t3 = _pc()
            kp = s.bk.parts()
            recs.append(dict(b=float(b), item_s=t1 - t0, months_s=t2 - t1, read_s=t3 - t2,
                             valuation_s=tb.t_val - tv0, **kp, book_bytes=s.bk.nbytes(),
                             feasible=sm['feasible'], digest=sm['digest']))
            if RELEASE:
                del s
                del m.Run[p, float(b)]
            recs[-1]['release_s'] = _pc() - t3
            recs[-1]['wall_s'] = _pc() - t0
            return self.F.TrialSummary(**sm)
        btol = 1e-9 * b0
        r0, a = rss(), _pc()
        res = self.F.funding_solve(trial, b0, xtol=max(1.0, btol), probe_min=btol,
                                   max_trials=MAXTR, verify=(1e-3,))
        rec['solve_s'] = _pc() - a
        rec['solve_rss'] = rss() - r0
        d = res.as_dict()
        rec.update(b0=b0, x=d['x'], x_hex=float(d['x']).hex() if d['x'] == d['x'] else 'nan',
                   status=d['status'], n_trials=d['trials'], history=d['history'], trials=recs,
                   phases=d['phases'])
        return d['x']

    def outer(self, o, rec):
        P = self.path_item(o, rec)
        r0, a = rss(), _pc()
        s = self.m.Run[o, 0.0]
        rec['outer_run_s'] = _pc() - a
        a = _pc()
        v = s.value(599)
        rec['outer_months_s'] = _pc() - a
        rec['outer_rss'] = rss() - r0
        rec['outer_end_value'] = float(v)
        rec['outer_parts'] = s.bk.parts()
        rec['outer_book_bytes'] = s.bk.nbytes()
        rec['target0'] = float(P.target0())
        return s

    def valuation(self, vid, p, stress, v, base_id, rec):
        e = self.inputs[p]
        P = self.path_item(p, rec, fill_from=v - 1 if v > 0 else -1)
        if v > 0:
            rec['v_start'] = float(P.v_start())
            rec['v_base'] = float(P.v_base)
            rec['start_state'] = e.get('start_state')
            b0 = float(P.v_start())
        else:
            b0 = float(P.liab_pv())
        rec['b0_cold'] = b0
        if self.warm and stress != 'base' and base_id in self.bel:
            xb, scale_b = self.bel[base_id]
            b0 = xb * (b0 / scale_b)
            rec['warm_from'] = base_id
        x = self.solve(p, P, b0, rec)
        if stress == 'base':
            self.bel[vid] = (x, rec['b0_cold'])
        return x

    def release_path(self, p):
        if not RELEASE:
            return
        e = self.inputs[p]
        del self.m.Path[p]
        self.alive.discard(p)
        e.pop('path_obj', None)
        if TRIM:
            import gc
            gc.collect()
            _trim()


_LIBC = None


def _trim():
    """Return the C heap's free pages to the system (glibc ``malloc_trim``)."""
    global _LIBC
    if _LIBC is None:
        import ctypes
        _LIBC = ctypes.CDLL('libc.so.6')
    _LIBC.malloc_trim(0)


def main(wl, n, nth, vid, warm, tag, save):
    sys.setrecursionlimit(100000)
    load = os.getloadavg()
    X = Ctx(wl, n, nth, warm)
    inputs, books, steps = plan(wl, n)
    if vid:
        steps = only(steps, vid)
    X.attach(inputs, books)
    a = _pc()
    if any(e.get('liab') == 'sec14s' for e in inputs.values()):
        X.w14path.load_sec(X.w14path.LIAB14, X.w14path.BOOKS[14])
    PP['liability_package'] = _pc() - a
    rss0 = rss()
    c0 = time.process_time()
    T0 = _pc()
    vals, outs = [], []
    held = {}
    for st in steps:
        if st[0] == 'outer':
            o = st[1]
            rec = dict(kind='outer', p=o, label=inputs[o].get('label'), rss_before=rss())
            a = _pc()
            held[o] = X.outer(o, rec)
            rec['wall_s'] = _pc() - a
            rec['rss_after'] = rss()
            outs.append(rec)
            print(json.dumps(dict(outer=o, wall=round(rec['wall_s'], 3),
                                  rss_mb=round(rss() / 2**20))), flush=True)
        elif st[0] == 'val':
            _, v_id, p, stress, v, base_id = st
            rec = dict(kind='val', id=v_id, p=p, stress=stress, v=v, rss_before=rss())
            a = _pc()
            X.valuation(v_id, p, stress, v, base_id, rec)
            rec['wall_s'] = _pc() - a
            later = [x for x in steps[steps.index(st) + 1:] if x[0] == 'val']
            if not any(inputs[x[2]].get('share') == p for x in later):
                X.release_path(p)
            rec['release_s'] = _pc() - a - rec['wall_s']
            rec['rss_after'] = rss()
            vals.append(rec)
            print(json.dumps(dict(id=v_id, wall=round(rec['wall_s'], 3),
                                  item=round(rec['path_item_s'], 3), fill=round(rec['fill_s'], 3),
                                  solve=round(rec['solve_s'], 3), x=rec['x'], st=rec['status'],
                                  tr=rec['n_trials'], rss_mb=round(rss() / 2**20))), flush=True)
        elif st[0] == 'release_outer':
            o = st[1]
            a = _pc()
            if RELEASE:
                held.pop(o, None)
                del X.m.Run[o, 0.0]
                X.release_path(o)
                k = inputs[o]['book']
                later = steps[steps.index(st) + 1:]
                if not any(x[0] == 'outer' and inputs[x[1]].get('book') == k for x in later):
                    del X.m.Book[k]                  # the book's last outer scenario is done
                    if TRIM:
                        import gc
                        gc.collect()
                        _trim()
            outs[-1]['release_s'] = _pc() - a
            outs[-1]['rss_after_release'] = rss()
    total = _pc() - T0
    out = dict(wl=wl, n=n, nth=nth, only=vid, warm=warm, tag=tag, release=RELEASE, trim=TRIM,
               mmap_threshold=os.environ.get('MALLOC_MMAP_THRESHOLD_'),
               maxtr=MAXTR, loadavg_start=load, loadavg_end=os.getloadavg(),
               affinity=sorted(os.sched_getaffinity(0)), build=str(BUILD),
               native=os.environ.get('ALM_NATIVE'), python=sys.version,
               process_parts=dict(PP), before_batch_s=T0 - _P_ENTRY,
               python_start_to_entry=None, rss_before_batch=rss0, rss_end=rss(),
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               total_batch_s=total, cpu_batch_s=time.process_time() - c0,
               books={str(k): v for k, v in X.brec.items()}, outers=outs, valuations=vals)
    if save:
        with open(os.environ.get('OUT', HERE / 'results' / 'batch.jsonl'), 'a') as f:
            f.write(json.dumps(out, default=float) + '\n')
    print(json.dumps(dict(wl=wl, n=n, nth=nth, tag=tag, total=round(total, 3),
                          before=round(T0 - _P_ENTRY, 3), vals=len(vals),
                          maxrss_mb=round(out['maxrss_mb']))))
    return out


if __name__ == '__main__':
    a = sys.argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d  # noqa: E731
    main(a[0], int(a[1]), int(opt('--nth', '1')), opt('--only'), '--warm' in a,
         opt('--tag', ''), '--save' in a)
