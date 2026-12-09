"""W1 equality of the kernel-held book (Cells ``nform_w1`` + ``nkern.kreal``) with the reference
runs of the plain step recorded by ``m2/wtape.py``.

usage: python check_w1.py TAPE [KIND] [PLAIN]
TAPE: a tape name (``0_replay_5000``, ``runberm_replay_5000``, ...).  KIND: live (default) | nomx (the exported model in W1_BUILD) | cy
(the compiled build in W1_BUILD).  PLAIN: 1 = the kernel's plain order (``kreal.set_plain``).
Compares every month: cash [C], collateral [NS], value, value before trades, value by rating
class [9]; diagnostics: receipts, haircut on receipts, MTM before/after, trade cash, FX
conversions, haircut on sales, sweep, floor, need, the plan kind, cohort order, rows, rows
held, merges; the full holdings (units per cohort) at the sampled months.
-> results/check_TAPE_KIND[_plain].json
"""
import json, os, sys, time
from pathlib import Path

import wenv  # noqa: F401
import numpy as np
import nalm_w1 as nw

HERE = Path(__file__).resolve().parent
BUILD = Path(os.environ.get('W1_BUILD', '/root/alm_build/m2/w1/cy'))


def model(kind, refs, tb, rec):
    if kind == 'live':
        return nw.build(refs, tb)
    if kind == 'nomx':                       # exported, not compiled
        sys.path.insert(0, str(BUILD))
        from NW1_nomx import mx_model as m
        nw.attach(m, refs, tb)
        return m
    name = f"{rec['meta']['run']}_{rec['meta']['mode']}_{rec['meta']['n']}"
    sys.path.insert(0, str(BUILD / 'cy'))
    import NW1_nomx_cy
    m = NW1_nomx_cy.mx_model
    nw.attach(m, refs, tb)
    return m


def rel(a, b, scale=0.0):
    """Max relative difference, each figure relative to max(|figure|, |scale|), ``scale`` the
    month's value (a balance swept to about 0 compares on the scale of the book)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = np.abs(a - b)
    s = np.maximum(np.abs(b), max(abs(scale), 1e-300))
    return float(np.max(d / s)) if d.size else 0.0


def compare(s, rec, C, NS, T, csa):
    ref = rec['ref']
    first = {}
    bad = {}
    maxrel = {}
    bymonth = {k: [0.0] * T for k in ('value', 'cash', 'coll', 'class_value')}
    KINDS = {'none': 0, 'fund': 3, 'reinvest': 2}
    for t in range(T):
        r = ref[t]
        got = dict(
            cash=[s.cash(k, t) for k in range(C)], coll=[s.coll(n, t) for n in range(NS)],
            value=s.value(t), value_pre=s.value_pre(t),
            class_value=[s.class_value(g, t) for g in range(9)],
            receipts=[s.receipts(k, t) for k in range(C)],
            rec_lost=[s.rec_lost(k, t) for k in range(C)],
            mtm_pre=[s.mtm_pre(n, t) for n in range(NS)],
            mtm_post=[s.mtm_post(n, t) for n in range(NS)],
            trade_cash=[s.tcash(k, t) for k in range(C)], conv=[s.conv(k, t) for k in range(C)],
            haircut=[s.sale_haircut(k, t) for k in range(C)],
            sweep=[s.sweep(k, t) for k in range(C)], cash_floor=s.floor(t),
            funding_need=s.need_reported(t), liquidity_pre=s.liq_pre(t),
            operating_base=s.op_base(t))
        exp = {k: r[k] for k in got}
        cm = np.asarray(r['coll'])
        exp['coll'] = [cm[n, csa[n]] for n in range(NS)]
        if np.count_nonzero(cm) > np.count_nonzero(exp['coll']):
            bad['coll_offdiag'] = bad.get('coll_offdiag', 0) + 1
        for k in got:
            g, e = np.asarray(got[k], float), np.asarray(exp[k], float)
            eq = np.array_equal(g.view(np.int64) if g.ndim else np.array([g]).view(np.int64),
                                e.view(np.int64) if e.ndim else np.array([e]).view(np.int64)) \
                or np.array_equal(g, e)
            if not eq:
                bad[k] = bad.get(k, 0) + 1
                first.setdefault(k, (t, got[k] if np.ndim(got[k]) else float(got[k]),
                                     e.tolist()))
                maxrel[k] = max(maxrel.get(k, 0.0), rel(g, e, r['value']))
                if k in bymonth:
                    bymonth[k][t] = rel(g, e, r['value'])
        # structure
        order = [s.coh_id(j, t) for j in range(s.cohorts(t))]
        if order != r['order']:
            bad['order'] = bad.get('order', 0) + 1
            first.setdefault('order', (t, order, r['order']))
        for k_, v_ in (('nrows', s.rows(t)), ('nheld', s.held(t))):
            if v_ != r[k_]:
                bad[k_] = bad.get(k_, 0) + 1
                first.setdefault(k_, (t, v_, r[k_]))
        kd = s.kind(t)
        exp_k = 1 if rec['meta']['decisions'] and t in set(rec['meta']['decisions']) else \
            KINDS.get(r['method'], -1)
        if kd != exp_k:
            bad['kind'] = bad.get('kind', 0) + 1
            first.setdefault('kind', (t, kd, r['method']))
    return bad, first, maxrel, bymonth


def holdings(s, rec):
    bad = 0
    first = None
    n = 0
    for t, q in rec['samples'].items():
        for j in range(s.cohorts(t)):
            d = s.coh_id(j, t)
            u = np.array([s.units(j, r, t) for r in range(s.coh_n(j, t))])
            n += 1
            e = q.get(d)
            if e is None or not np.array_equal(u, e):
                bad += 1
                if first is None:
                    first = (t, d, None if e is None else float(np.max(np.abs(u - e))))
    return dict(samples=len(rec['samples']), cohorts_checked=n, bad=bad, first=first)


def main(tape, kind='live', plain=0):
    sys.setrecursionlimit(100000)
    rec = nw.load_tape(tape)
    meta = rec['meta']
    path = nw.open_path(meta['run'], meta['n'])
    parts = {}
    refs, tb = nw.path_tab(path, rec, parts)
    kr = nw.kernel()
    kr.set_plain(plain)
    m = model(kind, refs, tb, rec)
    t0 = time.perf_counter()
    s = m.Run[0.0]
    T = meta['T']
    for t in range(T):
        s.value(t)
    run_s = time.perf_counter() - t0
    bad, first, maxrel, bymonth = compare(s, rec, meta['C'], meta['NS'], T, refs['csa_ccy'])
    h = holdings(s, rec)
    out = dict(tape=tape, kind=kind, plain=plain, months=T, run_s=run_s, parts=parts,
               bad=bad, first={k: str(v)[:400] for k, v in first.items()}, maxrel=maxrel,
               holdings=h, max_rows=max(r['nrows'] for r in rec['ref']),
               max_cohorts=max(len(r['order']) for r in rec['ref']),
               bit_equal=(not bad and h['bad'] == 0), rel_by_month=bymonth)
    sfx = '_plain' if plain else ''
    (HERE / 'results' / f'check_{tape}_{kind}{sfx}.json').write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ('tape', 'kind', 'plain', 'run_s', 'bad', 'maxrel',
                                          'holdings', 'bit_equal')}, indent=None))
    for k, v in out['first'].items():
        print(' first', k, v)


if __name__ == '__main__':
    a = sys.argv[1:]
    main(a[0], a[1] if len(a) > 1 else 'live', int(a[2]) if len(a) > 2 else 0)
