"""Parity of one variant in one runtime with the independent oracle; prints one JSON line.

usage: python parity.py VARIANT RUNTIME [WORKERS]
  VARIANT  fused | tables | chunked | cells | user_age
  RUNTIME  live | export | compiled
Static pool (16 loans) at three default levels (x1, x15, x60) and x15 with a 3% clean-up call
(the reserve release needs notes below the reserve target before the call): every waterfall
branch, see coverage in the output) and a revolving pool (12 loans, 18 purchase months buying 2-5 of 5
templates; a valuation date inside the revolving period). Compared: pool rows on the path
(7 rows), tranche cash on the path, pool rows of the base and two key-rate views at two or
three dates, and the FlowBook's V and K (value, five key rates, spread) at those dates.
"""
import json
import sys

import numpy as np

import runtime

VARIANTS = {'fused': {}, 'tables': {'method': 1}, 'chunked': {'method': 2},
            'cells': {'prepay_model': 2, 'default_model': 2},
            'user_age': {'prepay_model': 1, 'default_model': 1},
            'cpr_age': {'prepay_model': 1}}

sys.path.insert(1, str(runtime.env.HERE / 'tests'))   # the independent oracle lives with the tests
import market as M      # noqa: E402
import model as MD      # noqa: E402
import oracle as O      # noqa: E402
import params as P      # noqa: E402
import pool as PL       # noqa: E402


def relerr(a, b):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    return float(np.abs(a - b).max() / max(np.abs(b).max(), 1e-300))


def user_curves():
    c = MD.CHOICES
    cpr = [c['user_peak'] * a / c['user_ramp'] if a < c['user_ramp']
           else max(c['user_floor'], c['user_peak'] - c['user_decay'] * (a - c['user_ramp']))
           for a in range(P.NAGE)]
    cdr = [c['user_cdr_peak'] * a / c['user_cdr_ramp'] if a < c['user_cdr_ramp']
           else c['user_cdr_peak'] for a in range(P.NAGE)]
    return cpr, cdr


def beh_of(variant, cdr_base):
    d = {'cdr_base': cdr_base}
    if variant == 'user_age':
        cpr, cdr = user_curves()
        return O.ByAge(cpr=cpr, cdr=cdr, default=d)
    return O.Standard(default=d)


def compare(m, ref, dates, shocks, s=1):
    errs = {}
    p = m.Path[s]
    rows = p.rows()
    errs['rows'] = max(relerr(rows[k], ref['rows'][nm]) for k, nm in enumerate(O.ROWS))
    errs['cash'] = max(relerr([p.Deal.cash(w, j) for w in range(P.NW)], ref['cash'][j])
                       for j in range(4))
    fb = m.Book.book(s)
    e_rows, e_v, e_k = 0.0, 0.0, 0.0
    for v in dates:
        d = P.VDATES.index(v)
        D = p.Date[d]            # a Direct item, for inspection (its views are kept)
        base = ref['cond'][(v, -1)]
        e_v = max(e_v, relerr(fb.V[:, d], base['values']))
        scale = max(abs(x) for x in base['values'])        # risk errors relative to the value
        e_k = max(e_k, np.abs(fb.K[:, d, P.N_KR] - np.subtract(base['values_spread'], base['values'])).max() / scale)
        for sh in shocks:
            e = ref['cond'][(v, sh)]
            r = D.rows(sh + 1)
            e_rows = max(e_rows, max(relerr(r[k], e['rows'][nm]) for k, nm in enumerate(O.ROWS)))
            if sh >= 0:
                e_k = max(e_k, np.abs(fb.K[:, d, sh] - np.subtract(e['values'], base['values'])).max() / scale)
    errs.update(date_rows=e_rows, V=e_v, K=e_k)
    return errs


def loan_rows_err(m, pool, beh, v=60, s=1, loans=(0, 5, 11)):
    """Per-loan inspection rows (Path.loan_rows, Date.loan_rows in views 0, 1, 4) against the
    oracle's loan_rows (rows and the note rate from its states)."""
    lnp = M.curves(s)
    L = O.loans_of(pool)
    mr, idx, _ = M.view(lnp, -1)
    D = m.Path[s].Date[P.VDATES.index(v)]
    err = 0.0

    def ref(i, v0, st, cmr, cidx, k):
        rr, states = O.loan_rows(L[i], i, v0, st, cmr, cidx, beh, P.LAG, k, want_states=True)
        rate = [O.state_of(states, w)[1] if w >= v0 else 0.0 for w in range(P.NW)]
        return np.array([rr[r] for r in O.ROWS] + [rate]), states

    for i in loans:
        e, states = ref(i, 0, (pool['bal0'][i], pool['cpn0'][i], 0.0, [0.0] * P.LAG), mr, idx, 0)
        err = max(err, relerr(m.Path[s].loan_rows(i), e))
        sv = O.state_of(states, v)
        if sv[0] == 0.0 and not any(sv[3]):
            continue
        for x in (0, 1, 4):
            cmr, cidx, _ = M.view(lnp, v, x - 1)
            err = max(err, relerr(D.loan_rows(i, x), ref(i, v, sv, cmr, cidx, x)[0]))
    return err


def coverage(m, s=1):
    """Months in which each waterfall branch is taken on the path (Deal) and in date views."""
    p = m.Path[s]
    dl = p.Deal
    months = range(1, P.NW)
    out = {'reserve_draw': sum(dl.draw(w, j) > 0 for w in months for j in range(4)),
           'unpaid_interest': sum(dl.unpaid(w, j) > 0 for w in months for j in range(4)),
           'reserve_topup': sum(dl.topup(w) > 0 for w in months),
           'reserve_release': sum(dl.release(w) > 0 for w in months),
           'trigger_failed': sum(bool(dl.failed(w)) for w in months),
           'pro_rata': sum(bool(dl.prorata(w)) for w in months),
           'sequential': sum((not dl.prorata(w)) and dl.dist(w) > 0 for w in months),
           'excess_spread_used': sum(dl.use_ex(w) > 0 for w in months),
           'write_down': sum(dl.wd(w, j) > 0 for w in months for j in range(4)),
           'clean_up_call': sum(bool(dl.call(w)) for w in months)}
    return {k: int(v) for k, v in out.items()}


def main(variant, rt, workers=1):
    R = runtime.Runtime(rt)
    inputs = dict(VARIANTS[variant], chunk=5, threads=workers)
    out = {'variant': variant, 'runtime': rt, 'tag': runtime.env.TAG, 'workers': workers}
    worst = 0.0
    cov = {}
    for mult, call in ((1.0, 0.10), (15.0, 0.10), (60.0, 0.10), (15.0, 0.03)):
        pool = PL.make_pool(16, seed=3)
        cdr = P.DEFAULT['cdr_base'] * mult
        P.CALL_PCT = call
        try:
            ref = O.run(pool, M.curves(1), beh_of(variant, cdr), dates=(0, 60), shocks=(-1, 0, 3))
        finally:
            P.CALL_PCT = P.DEAL['call_pct']
        m = R.fresh(pool, workers=workers, cdr_base=cdr, terms={'call_pct': call}, **inputs)
        e = compare(m, ref, (0, 60), (-1, 0, 3))
        e['loan_rows'] = loan_rows_err(m, pool, beh_of(variant, cdr))
        out['static_x%g_call%g' % (mult, call)] = e
        worst = max(worst, max(e.values()))
        if rt == 'live':
            for k, v in coverage(m).items():
                cov[k] = cov.get(k, 0) + v
    pool = PL.make_pool(12, seed=3)
    tpl = PL.revolving_template(5)
    sched = PL.purchase_schedule(18, 5)
    ref = O.run_revolving(pool, tpl, sched, M.curves(1), beh_of(variant, P.DEFAULT['cdr_base']),
                          dates=(0, 12, 60), shocks=(-1, 0, 3))
    m = R.fresh(pool, tpl, sched, workers=workers, **inputs)
    e = compare(m, ref, (0, 12, 60), (-1, 0, 3))
    e['purchase'] = relerr([m.Path[1].purchase(c) for c in sched], [ref['A'][c] for c in sched])
    d12 = P.VDATES.index(12)
    e['purchase_v12_kr0'] = relerr([m.Path[1].Date[d12].purchase(1, c) for c in sched],
                                   [ref['cond'][(12, 0)]['A'][c] for c in sched])
    out['revolving'] = e
    worst = max(worst, max(e.values()))
    out['max'] = worst
    out['pass'] = worst < 1e-12
    if cov:
        out['coverage'] = cov
    return out


if __name__ == '__main__':
    print(json.dumps(main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1)))
