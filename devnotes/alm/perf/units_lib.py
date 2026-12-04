"""Unit costs of the library functions, by direct calls sized N = 1, 10, 100, 1,000 (5,000
where the book has them), each fitted as time per call = a + b x N.

The arguments are real: the W1 model (compiled, W1's inputs bound) is run to month CAP while
the calls of interest on the opening cohort (5,000 packages) and on the candidate pool are
captured; then each captured call is repeated on sub-books of N packages -- by instrument
family (BOND = fixed-rate bonds, government and corporate; FRN = floaters; IRS = interest-rate
swaps; ASSET_SWAP = bond + swap package; HEDGED_FX_BOND = EUR bond + FX forwards / cross-
currency legs) and in W1's mix ('MIX': the first N rows) -- with every per-package and
per-leg argument cut to those rows.  Times are exclusive (instr: nested library calls are
their own entries), per call, min and median of REPEATS repeats of a loop of >= 20 ms.

Two states of a book: 'warm' (the book's per-book caches -- leg entries, flow legs, codes --
already built, as for a cohort's second and later calls) and 'cold' (a fresh book: its first
call).

usage: python units_lib.py W1DIR OUT.json [--cap CAP]
"""
import json
import sys
import time
from dataclasses import replace, fields, is_dataclass
from types import SimpleNamespace

import _paths  # noqa: F401
import numpy as np

import instr
from model import export

pc = time.perf_counter
REPEATS = 5
MIN_LOOP = 0.02
FAM = ('BOND', 'FRN', 'IRS', 'ASSET_SWAP', 'HEDGED_FX_BOND', 'FXFWD')
SIZES = (1, 10, 100, 1000, 5000)
CAPTURE = {}
DONE = {}          # benches already on disk (resume)


# ------------------------------------------------------------------ capture

def capture(owner, name, key, pred):
    f = getattr(owner, name)

    def g(*a, **k):
        try:
            sel = pred(a, k)
        except Exception:
            sel = None
        if sel is not None and (key, sel) not in CAPTURE:
            CAPTURE[(key, sel)] = (a, k)
        return f(*a, **k)
    g._orig = f
    setattr(owner, name, g)


def restore(owner, name):
    g = getattr(owner, name)
    setattr(owner, name, getattr(g, '_orig', g))


def _origin(b):
    b = getattr(b, 'book', b)
    return int(b.pk_origin[0, 0]) if b.npkg else -9


def opening_at(months, mpos=None, mkw=None):
    """Select calls on the opening cohort (origin 0, all 5,000 packages) at given months."""
    def p(a, k):
        b = a[0]
        if getattr(b, 'npkg', 0) < 5000 or _origin(b) != 0:
            return None
        if mkw is not None:
            m = k.get(mkw)
        elif mpos is not None:
            m = a[mpos]
        else:
            m = next(int(x.as_of) for x in list(a) + list(k.values()) if hasattr(x, 'as_of')
                     and hasattr(x, 'date'))
        return int(m) if int(m) in months else None
    return p


def pool_at(months, mkw=None):
    """Calls on the struck candidate pool (~1,006 rows) at decision months."""
    def p(a, k):
        b = a[0]
        if getattr(b, 'npkg', 0) < 900 or _origin(b) == 0:
            return None
        m = k.get(mkw) if mkw else next(int(x.as_of) for x in list(a) + list(k.values())
                                          if hasattr(x, 'as_of') and hasattr(x, 'date'))
        return ('pool', int(m)) if int(m) in months else None
    return p


def purchased_at(months, mkw=None):
    """Calls on a purchased cohort (origin > 0, >= 50 packages) at given months: the first
    such call per month (key: month, origin)."""
    def p(a, k):
        b = a[0]
        if getattr(b, 'npkg', 0) < 50 or _origin(b) <= 0 or _origin(b) >= 10 ** 6:
            return None
        m = k.get(mkw) if mkw else next(int(x.as_of) for x in list(a) + list(k.values())
                                          if hasattr(x, 'as_of') and hasattr(x, 'date'))
        if int(m) not in months:
            return None
        if any(c[0] == p.key and c[1][0] == int(m) for c in CAPTURE):
            return None
        return (int(m), _origin(b))
    return p


# ------------------------------------------------------------------ cutting a call to N rows

def legs_of(b, rows):
    lo, pl = b.pk_lo, b.pk_leg
    return np.concatenate([pl[lo[p]:lo[p + 1]] for p in rows]).astype(np.int64) if len(rows) \
        else np.zeros(0, np.int64)


class Cutter:
    def __init__(self, book, rows, info, csas, cache=None):
        import almcore.assetlib as al
        self.src = book
        b = getattr(book, 'book', book)
        self.npkg, self.nleg = b.npkg, b.nleg
        self.rows = np.asarray(rows, np.int64)
        self.legs = legs_of(b, self.rows)
        key = (id(b), tuple(self.rows[:3]), len(self.rows))
        if cache is not None and key in cache:
            self.book = cache[key]
        else:
            self.book = al.attach(al.take(book, self.rows), info, csas, label='unit bench')
            if cache is not None:
                cache[key] = self.book

    def fresh(self, info, csas):
        import almcore.assetlib as al
        return al.attach(al.take(self.src, self.rows), info, csas, label='unit bench')

    def cut(self, x, book=None):
        from almcore.assetlib import UnitValues
        if x is self.src:
            return book if book is not None else self.book
        if isinstance(x, np.ndarray) and x.ndim >= 1 and x.dtype != object:
            if x.shape[0] == self.npkg:
                return x[self.rows]
            if x.shape[0] == self.nleg:
                return x[self.legs]
            return x
        if isinstance(x, UnitValues):
            return replace(x, **{f.name: self.cut(getattr(x, f.name)) for f in fields(x)
                                 if isinstance(getattr(x, f.name), np.ndarray)})
        if isinstance(x, SimpleNamespace):
            d = dict(vars(x))
            n = d.get('n')
            for kk, v in d.items():
                if isinstance(v, np.ndarray) and v.ndim >= 1 and n is not None and v.shape[0] == n:
                    d[kk] = v[self.rows]
            if n is not None:
                d['n'] = len(self.rows)
            return SimpleNamespace(**d)
        return x

    def call(self, a, k, book=None):
        return [self.cut(x, book) for x in a], {kk: self.cut(v, book) for kk, v in k.items()}


# ------------------------------------------------------------------ timing

def timed(key, fn, reps=REPEATS, incl=False):
    """Per-call exclusive (``incl``: inclusive) seconds of ``key`` while running ``fn`` in a
    loop of >= MIN_LOOP."""
    per = []
    for _ in range(reps):
        instr.reset()
        k = 0
        t0 = pc()
        while True:
            fn()
            k += 1
            if pc() - t0 > MIN_LOOP or k >= 500:
                break
        r = instr.REC[key]
        per.append((r.incl if incl else r.excl) / r.n)
    return dict(min=min(per), median=float(np.median(per)), all=per)


def timed_cold(key, make, call, reps=REPEATS, incl=False):
    """First call on a fresh book (its caches built inside the call)."""
    per = []
    for _ in range(max(reps, 5)):
        b = make()
        instr.reset()
        call(b)
        r = instr.REC[key]
        per.append((r.incl if incl else r.excl) / r.n)
    return dict(min=min(per), median=float(np.median(per)), all=per)


def fit(ns, ts):
    """time = a + b N, least squares weighted by 1 / t (relative errors), on per-call min
    times.  Returns a, b, R^2 (unweighted, on the times) and the worst relative residual."""
    n = np.asarray(ns, float)
    t = np.asarray(ts, float)
    if len(n) < 2 or np.ptp(n) == 0:
        return dict(a=float(t.mean()), b=0.0, r2=None, max_rel_resid=None, points=len(n))
    w = 1.0 / np.maximum(t, 1e-12)
    A = np.column_stack([np.ones_like(n), n]) * w[:, None]
    (a, b), *_ = np.linalg.lstsq(A, t * w, rcond=None)
    pred = a + b * n
    ss = ((t - t.mean()) ** 2).sum()
    r2 = 1.0 - ((t - pred) ** 2).sum() / ss if ss > 0 else None
    return dict(a=float(a), b=float(b), r2=float(r2) if r2 is not None else None,
                max_rel_resid=float(np.max(np.abs(pred - t) / t)), points=len(n))


def family_rows(book):
    b = getattr(book, 'book', book)
    fam = np.array(b.pk_family)
    return {f: np.nonzero(fam == f)[0] for f in FAM}


def sweep(key, book, info, csas, a, k, wrapped, out, label, cold=False, sizes=SIZES,
          families=True, cache=None, incl=False):
    """Time ``wrapped(*cut(a), **cut(k))`` at each size, in the mix and by family."""
    if label in DONE:
        out[label] = DONE[label]
        return out[label]
    res = {}
    groups = {'MIX': np.arange(getattr(book, 'npkg'))}
    if families:
        groups.update(family_rows(book))
    for g, rows_all in groups.items():
        pts = []
        for n in sizes:
            if n > len(rows_all):
                continue
            c = Cutter(book, rows_all[:n], info, csas, cache)
            ca, ck = c.call(a, k)
            try:
                wrapped(*ca, **ck)                          # warm the book's caches
                w = timed(key, lambda: wrapped(*ca, **ck), incl=incl)
                rec = dict(n=n, warm=w)
                if cold:
                    def call(bk, c=c):
                        x, y = c.call(a, k, bk)
                        wrapped(*x, **y)
                    rec['cold'] = timed_cold(key, lambda c=c: c.fresh(info, csas), call, incl=incl)
            except Exception as e:
                rec = dict(n=n, error=repr(e)[:300])
            pts.append(rec)
        ok = [p for p in pts if 'warm' in p]
        res[g] = dict(points=pts, fit_warm=fit([p['n'] for p in ok], [p['warm']['min'] for p in ok]))
        if cold and ok and all('cold' in p for p in ok):
            res[g]['fit_cold'] = fit([p['n'] for p in ok], [p['cold']['min'] for p in ok])
        print(label, g, res[g]['fit_warm'], file=sys.stderr, flush=True)
    out[label] = res
    return res


# ------------------------------------------------------------------ main

def main():
    folder, outp = sys.argv[1], sys.argv[2]
    cap = int(sys.argv[sys.argv.index('--cap') + 1]) if '--cap' in sys.argv else 300
    import almcore.assetlib as al
    import almcore.portfoliolib as pf
    import almcore.portfoliolib.decision as dec
    import almcore.mandate as md
    import almcore.marketlib as ml
    from model import helpers as mh

    instr.library(raw=False)
    m = export.load(folder, 'core_model_cy')
    P = m.Path[0]
    info, csas = m.Scenarios.set_info(), m.Universe.csas
    DM = (11, 119, 299)
    MONTHS = (0, 120, 300, 480, 599)
    # capture (on top of the instr wrappers: the captured functions are the wrapped ones)
    capture(pf, 'receipts_ccy', 'receipts_ccy', opening_at((0, 120, 299), mpos=3))
    capture(pf, 'mtm_by_netting', 'mtm_by_netting', opening_at(set(range(0, cap)), mpos=None)
            if False else (lambda a, k: 'any' if getattr(a[0], 'npkg', 0) >= 5000 else None))
    capture(dec, 'unit_table', 'unit_table', opening_at(DM, mkw='t'))
    capture(dec, 'unit_table', 'unit_table_pool', pool_at(DM, mkw='t'))
    NODES = tuple(d + 1 for d in DM)          # a close's context is the next node's (as_of)
    capture(dec, 'expected_ladder', 'expected_ladder', opening_at(NODES))
    capture(dec, 'expected_ladder', 'expected_ladder_pool', pool_at(NODES))
    # purchased cohorts (the run's own purchases: long bonds, swaps), at months / decisions
    import almcore.assetlib as al_
    for o, n, key, months, mkw in ((al_, 'values', 'values_p', (61, 181, 291), None),
                                   (al_, 'value_risk', 'value_risk_p', (120, 240), None),
                                   (dec, 'unit_table', 'unit_table_p', (119, 239), 't'),
                                   (dec, 'expected_ladder', 'expected_ladder_p', (120, 240), None)):
        pr = purchased_at(set(months), mkw)
        pr.key = key
        capture(o, n, key, pr)
    capture(md.Decisions, 'decide', 'decide',
            lambda a, k: (id(a[0]) % 100000, int(a[1].as_of)) if int(a[1].as_of) in DM else None)
    capture(mh, 'struck_pool', 'struck_pool',
            lambda a, k: int(a[1].as_of) - 1 if int(a[1].as_of) - 1 in DM else None)
    # contexts: base at a few nodes, shocked (decision stresses, key rates) at decision nodes
    capture(ml, 'make_context', 'make_context',
            lambda a, k: (int(a[2]), a[3] is not None) if int(a[2]) in (1, 12, 120, 300, 599) else None)
    R = P.Run[0]
    for t in range(R.v0(), cap):
        R.cash(t)
        R.coll(t)
    R2 = P.Run[2]
    for t in range(R2.v0(), cap):
        R2.cash(t)
        R2.coll(t)
    for o, n in ((al_, 'values'), (al_, 'value_risk'), (dec, 'unit_table'), (dec, 'expected_ladder'),
                 (pf, 'receipts_ccy'), (pf, 'mtm_by_netting'), (dec, 'unit_table'),
                 (dec, 'unit_table'), (dec, 'expected_ladder'), (dec, 'expected_ladder'),
                 (md.Decisions, 'decide'), (mh, 'struck_pool'), (ml, 'make_context')):
        restore(o, n)
    print('captured', sorted(map(str, CAPTURE)), file=sys.stderr, flush=True)

    ob = P.opening_book()
    plan = P.risk_plan()
    out = dict(folder=folder, cap=cap, repeats=REPEATS, min_loop_s=MIN_LOOP, sizes=SIZES,
               families=FAM, benches={})
    # resume: benches already on disk (written after each one) are kept and not re-timed
    try:
        with open(outp) as f:
            prev = json.load(f)
        if prev.get('folder') == folder and prev.get('cap') == cap:
            out['benches'] = prev.get('benches', {})
            print('resuming with', len(out['benches']), 'benches on disk', file=sys.stderr, flush=True)
    except (OSError, ValueError):
        pass
    B = out['benches']
    DONE.update(B)
    cache = {}

    def save():
        with open(outp, 'w') as f:
            json.dump(out, f, default=float)

    # monthly valuation of the opening book (aged), by family, at several months
    for t in MONTHS:
        ctx = P.ctx(t)
        sweep('assetlib.values', ob, info, csas, (ob, ctx), {}, al.values, B,
              f'values/opening/t{t}', cold=(t == 0), cache=cache)
    save()
    # the purchased cohorts: rows of the struck pool of the decision at 11, valued from 12 on
    pool11 = P.pool_struck(11, mh.pool_key(0.2, 0.0003, 0.5))[0]
    for t in (12, 120, 300, 480):
        sweep('assetlib.values', pool11, info, csas, (pool11, P.ctx(t)), {}, al.values, B,
              f'values/pool11/t{t}', sizes=(1, 10, 100, 1000), cache=cache)
    save()
    # derivative values for the margin (helpers.dval, inclusive of its nested attach and
    # values of the derivative view), the monthly receipts table per cohort; the struck pool
    # (a fresh book at each decision: 'cold' builds its derivative view)
    for t in (0, 300):
        sweep('helpers.dval', ob, info, csas, (ob, info, csas, P.ctx(t)), {}, mh.dval, B,
              f'dval/opening/t{t}', cache=cache, incl=True)
    sweep('helpers.dval', pool11, info, csas, (pool11, info, csas, P.ctx(11)), {}, mh.dval, B,
          'dval/pool11/t11', sizes=(1, 10, 100, 1000), cache=cache, incl=True, cold=True)
    sweep('assetlib.receipts', ob, info, csas, (ob, P.fixings(), 0, int(m.Path.horizon)), {},
          al.receipts, B, 'receipts_table/opening', cache=cache)
    # months held per package (the haircut rules' clock; called per cohort per month when a
    # haircut rule is on -- the Bermuda trial proxy, not W1): the opening book at month 300
    sweep('helpers.months_held', ob, info, csas, (ob, 300), {}, mh.months_held, B,
          'months_held/opening', families=False, cache=cache)
    save()
    # decision-time valuation with risk (17 columns, shocked contexts for context-routed ones)
    for dm in DM:
        sweep('assetlib.value_risk', ob, info, csas, (ob, P.ctx(dm), plan),
              dict(shocked=lambda j, dm=dm: P.ctx_shock(dm, j)), al.value_risk, B,
              f'value_risk/opening/dm{dm}', cache=cache)
    sweep('assetlib.value_risk', pool11, info, csas, (pool11, P.ctx(11), plan),
          dict(shocked=lambda j: P.ctx_shock(11, j)), al.value_risk, B, 'value_risk/pool/dm11',
          sizes=(1, 10, 100, 1000), cache=cache)
    save()
    # captured calls
    for (key, sel), (a, k) in sorted(CAPTURE.items(), key=lambda x: str(x[0])):
        bk = a[0]
        lib = {'receipts_ccy': ('portfoliolib.receipts_ccy', pf.receipts_ccy, True),
               'mtm_by_netting': ('portfoliolib.mtm_by_netting', pf.mtm_by_netting, False),
               'unit_table': ('decision.unit_table', dec.unit_table, True),
               'unit_table_pool': ('decision.unit_table', dec.unit_table, True),
               'expected_ladder': ('decision.expected_ladder', dec.expected_ladder, True),
               'expected_ladder_pool': ('decision.expected_ladder', dec.expected_ladder, True),
               'values_p': ('assetlib.values', al.values, False),
               'value_risk_p': ('assetlib.value_risk', al.value_risk, False),
               'unit_table_p': ('decision.unit_table', dec.unit_table, False),
               'expected_ladder_p': ('decision.expected_ladder', dec.expected_ladder, False)}
        if key in lib:
            ik, fn, cold = lib[key]
            sz = SIZES if bk.npkg >= 5000 else (1, 10, 100, 1000)
            if key.endswith('_p'):
                sz = tuple(x for x in (1, 10, 100) if x < bk.npkg) + (int(bk.npkg),)
            extra = ''
            if 'expected_ladder' in key:
                extra = f'/buckets{len(a[2])}'
            sweep(ik, bk, info, csas, a, k, fn, B, f'{key}/{sel}{extra}', cold=cold, sizes=sz,
                  families=key.startswith('expected') and not key.endswith('_p'), cache=cache)
            save()
    # struck pool per decision: candidates N (the template's rows)
    for (key, sel), (a, k) in CAPTURE.items():
        if key != 'struck_pool' or f'struck_pool/dm{sel}' in DONE:
            continue
        tpl = a[0]
        res = []
        for n in (1, 10, 100, 1000):
            if n > tpl.npkg:
                continue
            sub = al.take(tpl, np.arange(n))
            ca = (sub,) + tuple(a[1:])
            try:
                tm = timed('helpers.struck_pool', lambda: mh.struck_pool(*ca, **k), reps=3)
                rest = {kk: instr.REC[kk].excl / max(instr.REC[kk].n, 1) * instr.REC[kk].n /
                        max(instr.REC['helpers.struck_pool'].n, 1)
                        for kk in ('assetlib.reprice', 'assetlib.take', 'assetlib.attach')
                        if kk in instr.REC and instr.REC[kk].n}
                res.append(dict(n=n, warm=tm, nested_per_call=rest))
            except Exception as e:
                res.append(dict(n=n, error=repr(e)[:300]))
        ok = [p for p in res if 'warm' in p]
        B[f'struck_pool/dm{sel}'] = dict(points=res, fit_warm=fit(
            [p['n'] for p in ok], [p['warm']['min'] + sum(p['nested_per_call'].values()) for p in ok]))
        print('struck_pool', sel, B[f'struck_pool/dm{sel}']['fit_warm'], file=sys.stderr)
    save()
    # market contexts: base and shocked at several nodes
    for (key, sel), (a, k) in sorted(CAPTURE.items(), key=lambda x: str(x[0])):
        if key == 'make_context':
            B[f'make_context/{sel[0]}/{"shocked" if sel[1] else "base"}'] = dict(
                warm=timed('marketlib.make_context', lambda: ml.make_context(*a, **k)))
    save()
    # decisions: the rule (run 0) and the LP (run 2), each re-decided on its captured inputs
    # (stateless for the rule; for the LP the Decider's state is that of the last decision
    # captured -- a warm start from another decision) and on its candidates cut to N rows
    for (key, sel), (a, k) in sorted(CAPTURE.items(), key=lambda x: str(x[0])):
        if key != 'decide' or any(l.startswith('decide/') and l.endswith(f'/dm{sel[1]}') for l in DONE):
            continue
        dobj, inp = a[0], a[1]
        kind = 'lp' if dobj.loop.__class__.__name__ and getattr(
            dobj.loop, 'use', None) else None
        res = []
        nc = int(inp.cand.n)
        for n in (10, 100, 1000, nc):
            if n > nc:
                continue
            rows = np.arange(n)
            cand = Cutter.__new__(Cutter)
            cand.rows, cand.npkg, cand.nleg, cand.src, cand.legs = rows, -1, -1, None, rows
            sub = replace(inp, cand=cand.cut(inp.cand))
            try:
                instr.reset()
                tm = timed('mandate.decide', lambda: dobj.decide(sub, **k), reps=3, incl=True)
                parts = {kk: instr.REC[kk].excl / instr.REC['mandate.decide'].n
                         for kk in instr.REC if instr.REC[kk].n and kk != 'mandate.decide'}
                res.append(dict(n_cand=n, n_held=int(inp.held.n), warm=tm, parts_per_call=parts))
            except Exception as e:
                res.append(dict(n_cand=n, error=repr(e)[:300]))
        tag = 'run2_lp' if any('highs.run' in p.get('parts_per_call', {}) for p in res) else 'run0_rule'
        B[f'decide/{tag}/dm{sel[1]}'] = dict(points=res)
        print('decide', tag, sel, [(p.get('n_cand'), p.get('warm', {}).get('min')) for p in res],
              file=sys.stderr, flush=True)
        save()
    save()


if __name__ == '__main__':
    sys.setrecursionlimit(100_000)
    main()
