"""Phased run of the skeleton on any runtime (live modelx, exported, compiled).

The driver evaluates the model in phases so that the wall time splits by component:

  market       Market curves at every as-of month the run reads (base curve monthly for cash
               accrual and sales; base + J key-rate curves at decision dates)
  liab_actual  Actual.collect(s): the book's monthly payments and openings
  liab_val     Valuation.collect(v, s, shock) at every decision close, base + J keys
  opening      Assets[s] opening book (cohort 0) and its receipts block
  recursion    Portfolio[s] months -1..T-1 in order; inside it, kernel time is split by the
               kernels' own timers into asset unit economics (candidates, values, risk,
               receipts, take) and strategy kernels (select, priority_sale); the rest is the
               Cell layer of the recursion and the strategy.

``rerun_recursion`` deletes the Portfolio item and recomputes it, reusing the market and
liability caches (Assets/Liabilities items stay), for repeated timings of the Cell layer.
"""
import gc
import resource
import time

import numpy as np

UE_KERNELS = ('candidates', 'pool_values', 'pool_risk', 'values', 'risk', 'receipts', 'take',
              'opening_book')
STRATEGY_KERNELS = ('select', 'priority_sale')


def rss_mb():
    with open('/proc/self/status') as f:
        for line in f:
            if line.startswith('VmRSS:'):
                return int(line.split()[1]) / 1024.0
    return float('nan')


def peak_rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def _kern_split(kern, names):
    return sum(kern.TIMERS.get(n, [0.0, 0])[0] for n in names)


def recursion(model, s, kern, per_month=False):
    P = model.Portfolio[s]
    T = int(model.Portfolio.horizon)
    ue0, st0 = _kern_split(kern, UE_KERNELS), _kern_split(kern, STRATEGY_KERNELS)
    months = []
    t0 = time.perf_counter()
    for t in range(-1, T):
        m0 = time.perf_counter()
        P.cash(t)
        P.qty(t)
        if per_month:
            months.append(time.perf_counter() - m0)
    wall = time.perf_counter() - t0
    ue = _kern_split(kern, UE_KERNELS) - ue0
    st = _kern_split(kern, STRATEGY_KERNELS) - st0
    return {'wall': wall, 'ue_kernels': ue, 'strategy_kernels': st,
            'cell_layer': wall - ue - st, 'months': months}


def run(model, s, kern, collect_workers=None):
    """One full run on path s; returns the time split and the run's outputs."""
    kern.reset_timers()
    L, A = model.Liabilities[s], model.Assets[s]
    T = int(model.Portfolio.horizon)
    closes = tuple(model.Portfolio.closes)
    J = len(model.Strategy.key_months())
    split = {}
    wall0 = time.perf_counter()

    t0 = time.perf_counter()
    P = model.Portfolio[s]
    for t in range(T):
        P.acc(t)
    for a in range(0, T + 1):
        A.curve(a, -1)
    for v in closes:
        for j in range(J):
            A.curve(v + 1, j)
    split['market'] = time.perf_counter() - t0
    split['rss_after_market'] = rss_mb()

    t0 = time.perf_counter()
    L.actual_sums()
    split['liab_actual'] = time.perf_counter() - t0
    split['rss_after_liab_actual'] = rss_mb()

    t0 = time.perf_counter()
    for v in closes:
        L.value(v, -1)
        for j in range(J):
            L.value(v, j)
    split['liab_val'] = time.perf_counter() - t0
    split['rss_after_liab_val'] = rss_mb()

    t0 = time.perf_counter()
    A.opening_book()
    A.opening_receipts()
    split['opening'] = time.perf_counter() - t0

    rec = recursion(model, s, kern, per_month=True)
    split['recursion'] = rec['wall']
    split['rss_after_recursion'] = rss_mb()
    split['wall'] = time.perf_counter() - wall0
    split['rec_ue_kernels'] = rec['ue_kernels']
    split['rec_strategy_kernels'] = rec['strategy_kernels']
    split['rec_cell_layer'] = rec['cell_layer']
    split['kernel_timers'] = {k: list(v) for k, v in kern.TIMERS.items()}
    return split, rec['months']


def rerun_recursion(model, s, kern, repeats):
    """Repeat the Portfolio recursion on a fresh Portfolio item, market and liabilities
    cached.  Returns one record per repeat."""
    out = []
    for _ in range(repeats):
        del model.Portfolio[s]
        gc.collect()
        kern.reset_timers()
        r = recursion(model, s, kern)
        r.pop('months')
        r['timers'] = {k: list(v) for k, v in kern.TIMERS.items()}
        out.append(r)
    return out


def outputs(model, s):
    """Results, identities and the trade log of a finished run (cache hits + identity Cells)."""
    P = model.Portfolio[s]
    T = int(model.Portfolio.horizon)
    closes = tuple(c for c in model.Portfolio.closes if c >= 0)
    res = {'T': T, 'months': {}}
    worst = {'cash': 0.0, 'units': 0.0, 'value': 0.0, 'parts': 0.0}
    t0 = time.perf_counter()
    for t in range(0, T):
        mv = P.market_value(t)
        bal = max(abs(mv), 1.0)
        ic, iu = P.id_cash(t), P.id_units(t)
        worst['cash'] = max(worst['cash'], abs(ic) / bal)
        worst['units'] = max(worst['units'], iu)
        if P.is_decision(t) or t == T - 1:
            worst['value'] = max(worst['value'], abs(P.id_value(t)) / bal)
            worst['parts'] = max(worst['parts'], abs(P.id_parts(t)) / bal)
        res['months'][t] = {
            'cash': P.cash(t), 'receipts': P.receipts(t), 'payment': P.liab.payment(t),
            'mv': mv, 'live_rows': P.live_rows(t), 'live_cohorts': len(P.qty(t)),
            'created_rows': P.created_rows(t), 'shortfall': P.shortfall(t),
            'traded': len(P.trades(t)['dq'])}
    res['identities_rel'] = worst
    res['identity_seconds'] = time.perf_counter() - t0
    dec = {}
    for t in closes:
        d = (t + 1) // 12
        sel = P.selection(d)
        dec[t] = {'pool': int(sel['pool']), 'selected': int(len(sel['rows'])),
                  'budget': P.budget(t), 'floor': P.cash_floor(t),
                  'liab_value': P.liab.value(t, -1),
                  'gap_pre_norm': float(np.linalg.norm(P.gap_pre(t))),
                  'gap_post_norm': float(np.linalg.norm(P.gap_post(t))),
                  'liab_sens_norm': float(np.linalg.norm(P.liab.sensitivities(t))),
                  'gap_post': [float(x) for x in P.gap_post(t)]}
    res['decisions'] = dec
    res['opening_target'] = P.opening_target()
    res['closing_cash'] = P.cash(T - 1)
    res['closing_mv'] = P.market_value(T - 1)
    return res


def trade_log(model, s):
    """Everything the independent replay needs, read from the model."""
    P = model.Portfolio[s]
    T = int(model.Portfolio.horizon)
    log = {'T': T, 'cash0': P.cash0(), 'opening_qty': {k: np.array(v) for k, v in P.qty(-1).items()},
           'books': {}, 'trades': {}, 'acc': [], 'payment': [],
           'closing_qty': {k: np.array(v) for k, v in P.qty(T - 1).items()},
           'closing_cash': P.cash(T - 1)}
    for t in range(T):
        log['acc'].append(P.acc(t))
        log['payment'].append(P.liab.payment(t))
        pl = P.trades(t)
        if pl['dq']:
            log['trades'][t] = {d: (np.array(pl['dq'][d]), np.array(pl['price'][d]))
                                for d in pl['dq']}
    ds = {0}
    for t in log['trades']:
        ds.update(log['trades'][t])
    for d in sorted(ds):
        b = P.cohort(d)
        log['books'][d] = {k: (np.array(b[k]) if hasattr(b[k], '__len__') else b[k])
                           for k in ('issue', 'maturity', 'coupon', 'freq')}
    return log


# ----------------------------------------------------------------------------- cache inventory

def deep_nbytes(obj, seen=None):
    if seen is None:
        seen = set()
    if id(obj) in seen:
        return 0
    seen.add(id(obj))
    if isinstance(obj, np.ndarray):
        return obj.nbytes if obj.base is None or id(obj.base) not in seen else 0
    if isinstance(obj, dict):
        return sum(deep_nbytes(v, seen) for v in obj.values())
    if isinstance(obj, (list, tuple)):
        return sum(deep_nbytes(v, seen) for v in obj)
    return 0


def _space_objects(model):
    """(name, space object) for every exported/compiled space and item space."""
    out = []
    for name in ('Market', 'Actual', 'Valuation', 'Liabilities', 'Assets', 'Portfolio',
                 'Strategy', 'ESG', 'Data'):
        sp = getattr(model, name, None)
        if sp is None:
            continue
        out.append((name, sp))
        items = getattr(sp, '_mx_itemspaces', None) or {}
        for key, it in list(items.items()):
            out.append((name + '[' + repr(key) + ']', it))
    return out


def inventory_exported(model):
    """Cached entries and array bytes by Space (and by Cell for the ALM Spaces) in an
    exported or compiled model, by walking its ``_v_`` dict caches."""
    by_space, by_cell = {}, {}
    for name, sp in _space_objects(model):
        base = name.split('[')[0]
        rec = by_space.setdefault(base, {'items': 0, 'entries': 0, 'bytes': 0})
        if name != base:
            rec['items'] += 1
        for attr in dir(type(sp)) + list(getattr(sp, '__dict__', {})):
            if not attr.startswith('_v_'):
                continue
            try:
                v = getattr(sp, attr)
            except Exception:
                continue
            if isinstance(v, dict):
                n, b = len(v), deep_nbytes(v)
            else:
                continue
            rec['entries'] += n
            rec['bytes'] += b
            if base in ('Portfolio', 'Assets', 'Liabilities'):
                c = by_cell.setdefault(base + '.' + attr[3:], {'entries': 0, 'bytes': 0})
                c['entries'] += n
                c['bytes'] += b
    return by_space, by_cell


def inventory_live(model):
    by_space, by_cell = {}, {}
    for name in ('Market', 'Actual', 'Valuation', 'Liabilities', 'Assets', 'Portfolio',
                 'Strategy', 'ESG', 'Data'):
        sp = model.spaces[name]
        spaces = [sp] + list(sp.itemspaces.values()) if hasattr(sp, 'itemspaces') else [sp]
        rec = by_space.setdefault(name, {'items': len(spaces) - 1, 'entries': 0, 'bytes': 0})
        for it in spaces:
            for cname, c in it.cells.items():
                try:
                    n = len(c)
                    vals = list(c.values()) if n else []
                except Exception:
                    continue
                b = deep_nbytes(vals)
                rec['entries'] += n
                rec['bytes'] += b
                if name in ('Portfolio', 'Assets', 'Liabilities'):
                    e = by_cell.setdefault(name + '.' + cname, {'entries': 0, 'bytes': 0})
                    e['entries'] += n
                    e['bytes'] += b
    return by_space, by_cell


def dead_cohorts(model, s):
    """Cohorts whose rows have all matured by the horizon: what each still holds in cache."""
    P = model.Portfolio[s]
    T = int(model.Portfolio.horizon)
    final = P.qty(T - 1)
    out = {}
    for d in range(0, (T - 1) // 12 + 1):
        if d and not len(P.selection(d)['units']):
            continue
        if d in final:
            continue
        b = P.cohort(d)
        out[d] = {'rows': int(b['n']), 'book_bytes': deep_nbytes(b),
                  'receipts_bytes': int(P.cohort_receipts(d).nbytes)}
    return out


def release_probe(model, s, live):
    """Can a fully matured cohort's cached blocks be released?  Live modelx: clear its receipts
    block and count what else is cleared (dependents).  Exported/compiled: pop the dict entry;
    nothing is invalidated (there is no dependency tracking)."""
    P = model.Portfolio[s]
    T = int(model.Portfolio.horizon)
    dead = dead_cohorts(model, s)
    if not dead:
        return {'dead': 0}
    d = sorted(dead)[0]
    if live:
        def count():
            return {n: len(c) for n, c in P.cells.items()}
        before = count()
        P.cohort_receipts.clear_at(d)
        after = count()
        lost = {n: before[n] - after[n] for n in before if before[n] != after[n]}
        return {'cohort': d, 'cleared_by_cell': lost,
                'cash_T_still_cached': (T - 1) in P.cash, 'entries_before': sum(before.values()),
                'entries_after': sum(after.values())}
    cache = getattr(P, '_v_cohort_receipts', None)
    if cache is None:
        return {'cohort': d, 'error': 'no Python-visible _v_cohort_receipts cache'}
    n = deep_nbytes(cache.get(d))
    cache.pop(d, None)
    return {'cohort': d, 'released_bytes': n, 'cash_T_still_cached': (T - 1) in P._v_cash
            if isinstance(getattr(P, '_v_cash', None), dict) else 'native cache'}
