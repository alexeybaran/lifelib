"""The attribution: unit costs (measured on separate small models and by direct calls) x counts
(observed in the full-size runs, and expected from the model's structure) = predicted
seconds, set against the measured seconds per component.

Reads results/ (full/, sizes/, units/, abs/), writes results/attribution.json (every number of
REPORT.md's tables) and results/tables.md (the tables themselves).

usage: python attribute.py
"""
import glob
import json
import math
import os
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE / 'results'
FAM = ('BOND', 'FRN', 'IRS', 'ASSET_SWAP', 'HEDGED_FX_BOND', 'FXFWD', 'FLOWS', 'OTHER')
OUT = {}
NAN = float('nan')


# ================================================================== files

def jload(p):
    with open(p) as f:
        t = f.read()
    return json.loads(t[t.index('{'):])


def files(pat):
    return sorted(glob.glob(str(RES / pat)))


def runs(pat):
    return [jload(p) for p in files(pat)]


def isnan(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def stats(xs):
    xs = [float(x) for x in xs if not isnan(x)]
    if not xs:
        return None
    mn = min(xs)
    return dict(min=mn, median=float(np.median(xs)), max=max(xs), n=len(xs),
                spread_pct=100.0 * (max(xs) - mn) / mn if mn > 0 else None)


def lsq(x, y, w=None):
    """y = a + b x, least squares (weights w); R^2 and worst relative residual."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) == 0:
        return dict(a=NAN, b=NAN, r2=None, max_rel_resid=None, points=0)
    if len(x) < 2 or np.ptp(x) == 0:
        return dict(a=float(np.mean(y)), b=0.0, r2=None, max_rel_resid=None, points=len(x))
    w = np.ones_like(x) if w is None else np.asarray(w, float)
    A = np.column_stack([np.ones_like(x), x]) * w[:, None]
    (a, b), *_ = np.linalg.lstsq(A, y * w, rcond=None)
    p = a + b * x
    ss = ((y - y.mean()) ** 2).sum()
    return dict(a=float(a), b=float(b), r2=float(1 - ((y - p) ** 2).sum() / ss) if ss > 0 else None,
                max_rel_resid=float(np.max(np.abs(p - y) / np.maximum(np.abs(y), 1e-12))),
                points=len(x))


# ================================================================== calibration

def wrapper_cost():
    w = runs('units/wrapper_*.json')
    return dict(self=float(np.median([x['self_excl_per_call_s'] for x in w])),
                parent=float(np.median([x['parent_excl_excess_per_child_s'] for x in w])),
                bookkeeping=float(np.median([x['bookkeeping_per_call_s'] for x in w])),
                wall=float(np.median([x['wall_excess_per_call_s'] for x in w])),
                repeats=len(w))


WC = None


# ================================================================== components

COMPONENTS = [
    ('Load and bind', 'per run: load the package, bind the inputs'),
    ('Scenario path, fixings, market Cells', 'per month of the path'),
    ('Market contexts', 'per context (base per node; shocked per decision x stress, per close x key rate)'),
    ('Liabilities: projection (Actual)', 'per run; item = model point x month'),
    ('Liabilities: valuation at a close', 'per close; item = model point x month projected'),
    ('Liabilities: key-rate sensitivities', 'per close (5 key rates); item = model point x month projected'),
    ('Liabilities: expected flows', 'per close'),
    ('Opening receipts table', 'per run; item = package of the opening book'),
    ('Monthly valuation of the book', 'per cohort x month; item = package'),
    ('Derivative valuation (margin, stresses)', 'per cohort x month, and per cohort x stress at decisions; item = package'),
    ('Receipts per cohort per month', 'per cohort x month; item = package'),
    ('Collateral and netting', 'per cohort x netting call; item = package'),
    ('Candidate pool: strike and valuation', 'per decision; item = candidate'),
    ('Held cohorts: valuation with risk', 'per held cohort x decision; item = package (17 risk columns)'),
    ('Unit tables', 'per cohort x decision; item = package'),
    ('Expected ladders', 'per cohort x decision; item = package'),
    ('Decide: rule', 'per decision'),
    ('Decide: shared steps (posting, buffer, mandate objects)', 'per decision'),
    ('Decide: LP build and extraction', 'per decision'),
    ('Decide: LP solve (HiGHS)', 'per HiGHS solve; item = LP row'),
    ('Plan checks', 'per month / decision'),
    ('Trade application', 'per month with trades; item = package held'),
    ('Funding sale', 'per funding month'),
    ('Haircut clock (months held)', 'per cohort x month with a haircut rule; item = package'),
    ('Cohort creation and merging', 'per new cohort; item = package'),
    ('Other library', 'per call'),
    ('Model code in the run (Cells)', 'per Cell evaluation'),
    ('Read-back: library', 'per call; item = package'),
    ('Read-back: Cells (limit check and the rest)', 'per month; item = package held'),
]
CNAMES = [c[0] for c in COMPONENTS]
UNIT = dict(COMPONENTS)

LIB_MAP = [
    # (key regex, caller regex or None, cohort class or None, phase or None) -> component
    (r'^abs\.loans$', None, None, 'abs', 'ABS: loan kernel'),
    (r'^abs\.legbook$', None, None, 'abs', 'ABS: tranche leg books'),
    (r'^abs\.legkernel\.value$', None, None, 'abs', 'ABS: tranche valuation (leg kernel)'),
    (r'^abs\.legkernel\.calibrate$', None, None, 'abs', 'ABS: spread calibration'),
    (r'^assetlib\.', None, None, 'abs', 'ABS: spread risk at risk nodes'),
    (r'^marketlib\.make_context$', None, None, 'abs', 'ABS: market contexts of the views'),
    (r'.*', None, None, 'abs', 'ABS: other library'),
    (r'^marketlib\.make_context$', None, None, None, 'Market contexts'),
    (r'^marketlib\.fixings$', None, None, None, 'Scenario path, fixings, market Cells'),
    (r'.*', None, None, 'opening_R', 'Opening receipts table'),
    (r'.*', None, None, 'report', 'Read-back: library'),
    (r'.*', None, None, 'liabilities', 'Liabilities: valuation at a close'),
    (r'.*', None, None, 'market', 'Scenario path, fixings, market Cells'),
    (r'.*', r'struck_pool', None, None, 'Candidate pool: strike and valuation'),
    (r'^helpers\.(struck_pool|eligible|pool_key|pool_costs)$|^assetlib\.reprice$', None, None, None,
     'Candidate pool: strike and valuation'),
    (r'^assetlib\.(values|attach)$', r'helpers\.dval', None, None, 'Derivative valuation (margin, stresses)'),
    (r'^helpers\.dval$', None, None, None, 'Derivative valuation (margin, stresses)'),
    (r'^assetlib\.(value_risk|values|take)$', None, 'pool', None, 'Candidate pool: strike and valuation'),
    (r'^assetlib\.values$', r'plan_trades', None, None, 'Trade application'),
    (r'^assetlib\.values$', None, None, None, 'Monthly valuation of the book'),
    (r'^assetlib\.value_risk$', None, None, None, 'Held cohorts: valuation with risk'),
    (r'^portfoliolib\.(receipts_ccy|by_ccy)$', None, None, None, 'Receipts per cohort per month'),
    (r'^portfoliolib\.(mtm_by_netting|coll_matrix)$', None, None, None, 'Collateral and netting'),
    (r'^decision\.(unit_table|deriv_annuity_cost|deriv_notional|deriv_cost|stack|empty_held|cand_dvd)$',
     None, None, None, 'Unit tables'),
    (r'^decision\.expected_ladder$', None, None, None, 'Expected ladders'),
    (r'^rule\.decide$', None, None, None, 'Decide: rule'),
    (r'^(mandate\.decide|decision\.(to_mandate_objects|plan_from_units|liquidity|post_units|post_buffer|post_bracket)|buffers\.bracket)$',
     None, None, None, 'Decide: shared steps (posting, buffer, mandate objects)'),
    (r'^highs\.run$', None, None, None, 'Decide: LP solve (HiGHS)'),
    (r'^lp\.(decision_data|model_build|matrix|to_tradeplan)$', None, None, None, 'Decide: LP build and extraction'),
    (r'^(plancheck\..*|decision\.liquidity_after|portfoliolib\.(check_applied|take_plan|check_decision_plan)|lp\.check_plan)$',
     None, None, None, 'Plan checks'),
    (r'^(portfoliolib\.(apply|trade_cash|empty_plan|fx_convert)|helpers\.(plan_trades|plan_fx|liquidity|with_funding|merge_reinvest|core_buy_cost))$',
     None, None, None, 'Trade application'),
    (r'^helpers\.months_held$', None, None, None, 'Haircut clock (months held)'),
    (r'^(portfoliolib\.funding_sale|strategy\.(fund|half_spreads|reinvest)|helpers\.(core_sale_cost|check_fund|reinvested_sold))$',
     None, None, None, 'Funding sale'),
    (r'^(assetlib\.(take|attach|merge|concat|receipts)|portfoliolib\.merge_candidates)$', None, None, None,
     'Cohort creation and merging'),
    (r'.*', None, None, None, 'Other library'),
]


def comp_of(key, caller='', cls=None, phase=None):
    for kre, cre, c, ph, comp in LIB_MAP:
        if ph is not None and ph != phase:
            continue
        if not re.search(kre, key):
            continue
        if cre is not None and not re.search(cre, caller or ''):
            continue
        if c is not None and c != cls:
            continue
        return comp
    return 'Other library'


def is_lib(k):
    return not k.startswith(('cell:', 'space:', 'call:', '__'))


def parse_bin(k):
    ph, caller, cls, mb, ab = k.split('|')
    rid = None
    if ':' in ph:
        rid, ph = ph.split(':', 1)
    return rid, ph, caller, cls, int(mb), int(ab)


def key_bins(rec, rid, phase=None):
    """The bins of one record for run ``rid`` (in a multi-run process the phase reads 'r:phase')."""
    out = []
    for bk, b in rec.get('bins', {}).items():
        r_, ph, caller, cls, mb, ab = parse_bin(bk)
        if r_ is not None and r_ != str(rid):
            continue
        if phase is not None and ph != phase:
            continue
        out.append((ph, caller, cls, mb, ab, b))
    return out


def has_bins_for(rec, rid, ph, calls):
    """Bins usable for (run, phase): their calls add up to the phase record's calls."""
    if 'bins' not in rec:
        return None
    bl = key_bins(rec, rid, ph)
    return bl if sum(b[5][0] for b in bl) == calls else None


# ================================================================== unit costs: direct calls

def fit_min(ns, ts):
    """units_lib.fit: t = a + b N, weighted by 1 / t."""
    n, t = np.asarray(ns, float), np.asarray(ts, float)
    if len(n) < 2 or np.ptp(n) == 0:
        return dict(a=float(t.mean()) if len(t) else NAN, b=0.0, r2=None, max_rel_resid=None, points=len(n))
    w = 1.0 / np.maximum(t, 1e-12)
    A = np.column_stack([np.ones_like(n), n]) * w[:, None]
    (a, b), *_ = np.linalg.lstsq(A, t * w, rcond=None)
    pred = a + b * n
    ss = ((t - t.mean()) ** 2).sum()
    r2 = 1.0 - ((t - pred) ** 2).sum() / ss if ss > 0 else None
    return dict(a=float(a), b=float(b), r2=float(r2) if r2 is not None else None,
                max_rel_resid=float(np.max(np.abs(pred - t) / t)), points=len(n))


MERGE = os.environ.get('ATTR_MERGE', 'median')  # 'min': the sensitivity run (results/min_units/)


def pick(alts, key):
    """The middle run of three (MERGE = 'median': as the full-size runs' median), or the
    minimum over the runs (MERGE = 'min')."""
    alts = sorted(alts, key=key)
    return alts[0] if MERGE == 'min' else alts[(len(alts) - 1) // 2]


def merge_benches(files):
    """The direct-call benches of several units_lib runs (fresh processes): per point the
    minimum over the runs (or the median run: ATTR_MERGE), the fits redone on them. Also the
    spread between the runs (per point: max / min - 1) for the report."""
    Bs = [json.load(open(f))['benches'] for f in files]
    if len(Bs) == 1:
        return Bs[0], {}
    out, spread = {}, []
    for lab in Bs[0]:
        recs = [B[lab] for B in Bs if lab in B]
        r0 = recs[0]
        if lab.startswith('decide/'):
            pts = []
            for i, p in enumerate(r0['points']):
                alts = [r['points'][i] for r in recs if i < len(r['points']) and 'warm' in r['points'][i]]
                if alts:
                    best = pick(alts, key=lambda q: q['warm']['min'])
                    spread.append(max(q['warm']['min'] for q in alts) / best['warm']['min'] - 1)
                    pts.append(best)
                else:
                    pts.append(p)
            out[lab] = dict(points=pts)
        elif lab.startswith('make_context/'):
            ws = [r['warm']['min'] for r in recs]
            spread.append(max(ws) / min(ws) - 1)
            out[lab] = pick(recs, key=lambda r: r['warm']['min'])
        elif lab.startswith('struck_pool/'):
            def val(q):
                return q['warm']['min'] + sum(q.get('nested_per_call', {}).values())
            pts = []
            for i, p in enumerate(r0['points']):
                alts = [r['points'][i] for r in recs if i < len(r['points']) and 'warm' in r['points'][i]]
                if alts:
                    spread.append(max(val(q) for q in alts) / min(val(q) for q in alts) - 1)
                    pts.append(pick(alts, key=val))
            ok = [q for q in pts if 'warm' in q]
            out[lab] = dict(points=pts, fit_warm=fit_min([q['n'] for q in ok], [val(q) for q in ok]))
        else:
            g_out = {}
            for g, gr in r0.items():
                pts = []
                for i, p in enumerate(gr['points']):
                    alts = [r[g]['points'][i] for r in recs
                            if g in r and i < len(r[g]['points']) and 'warm' in r[g]['points'][i]]
                    if alts:
                        spread.append(max(q['warm']['min'] for q in alts) / min(q['warm']['min'] for q in alts) - 1)
                        pts.append(pick(alts, key=lambda q: q['warm']['min']))
                ok = [q for q in pts if 'warm' in q]
                g_out[g] = dict(points=pts, fit_warm=fit_min([q['n'] for q in ok], [q['warm']['min'] for q in ok]))
                if 'fit_cold' in gr:
                    g_out[g]['fit_cold'] = gr['fit_cold']
            out[lab] = g_out
    sp = np.array(spread) if spread else np.zeros(1)
    return out, dict(runs=len(Bs), points=len(spread), median_pct=float(100 * np.median(sp)),
                     p90_pct=float(100 * np.quantile(sp, 0.9)), max_pct=float(100 * sp.max()))


class Units:
    def __init__(self):
        env = os.environ.get('ATTR_UNITS_LIB')
        files = [Path(env)] if env else \
            [p for p in [RES / 'units' / 'lib_w1.raw.json'] + sorted((RES / 'units').glob('lib_w1_rep*.raw.json'))
             if p.exists()]
        self.B, self.repeat_spread = merge_benches(files) if files else ({}, {})
        self.files = [str(f.relative_to(RES)) if RES in f.parents else str(f) for f in files]

    def fitw(self, label, group='MIX'):
        g = self.B.get(label, {}).get(group)
        if not g:
            return None
        f = g.get('fit_warm')
        if f is None or isnan(f.get('a')) or f.get('points', 0) < 2:
            return None
        return f

    def grid(self, labels, xs, group='MIX'):
        X, A, Bv = [], [], []
        for lab, x in zip(labels, xs):
            f = self.fitw(lab, group)
            if f is not None:
                X.append(x)
                A.append(f['a'])
                Bv.append(max(f['b'], 0.0))
        o = np.argsort(X)
        return np.array(X, float)[o], np.array(A, float)[o], np.array(Bv, float)[o]


U = None


def interp(x, X, Y):
    if len(X) == 0:
        return NAN
    return float(np.interp(x, X, Y))


class Grid:
    """a(x), b(x) of a function's direct-call fits by cohort class (opening / purchased /
    pool) and instrument family; x = the context's month, the cohort's age, or none."""

    def __init__(self, name, by_class, xkind):
        self.name, self.g, self.xkind = name, by_class, xkind

    def ab(self, cls, m, age, fam_frac=None):
        c = cls if cls in self.g else ('purchased' if 'purchased' in self.g else next(iter(self.g)))
        kind = self.xkind.get(c, 'month')
        x = {'month': m, 'age': max(age, 0), 'none': 0}[kind]
        G = self.g[c]
        X, A, Bm = G['MIX']
        a = interp(x, X, A)
        b = interp(x, X, Bm)
        if fam_frac is not None and sum(fam_frac[:5]) > 0 and len(G) > 1:
            bb, used = 0.0, 0.0
            for i, f in enumerate(FAM[:5]):
                if fam_frac[i] > 0:
                    Xf, _, Bf = G.get(f, (np.array([]),) * 3)
                    if len(Xf) >= 2:
                        bb += fam_frac[i] * interp(x, Xf, Bf)
                        used += fam_frac[i]
            b = bb + (1.0 - used) * b
        return a, b


def node_of(label):
    m = re.search(r"/(?:\('pool', )?(\d+)\)?", label)
    return int(m.group(1)) if m else 0


def purchased_grid(prefix, shift=0):
    """Fits of captured calls on the run's own purchased cohorts ('<prefix>/(month, origin)'),
    x = the cohort's age at the call (month - origin + shift)."""
    labs = [l for l in U.B if l.startswith(prefix + '/(')]
    xs = []
    for l in labs:
        m, o = (int(v) for v in re.search(r'\((-?\d+), (-?\d+)\)', l).groups())
        xs.append(m - o + shift)
    g = U.grid(labs, xs)
    return {'MIX': g} if len(g[0]) else None


def build_benched():
    """Unit-cost models (direct calls, units_lib) of the benchmarked library functions."""
    B = {}
    FG = ('MIX',) + FAM[:5]
    op_t = (0, 120, 300, 480, 599)
    pl_t = (12, 120, 300, 480)
    vop = {g: U.grid([f'values/opening/t{t}' for t in op_t], [t + 1 for t in op_t], g) for g in FG}
    vpl = {g: U.grid([f'values/pool11/t{t}' for t in pl_t], [t + 1 - 12 for t in pl_t], g) for g in FG}
    first = {g: (v[0][:1], v[1][:1], v[2][:1]) for g, v in vpl.items()}
    vpp = purchased_grid('values_p')
    B['assetlib.values'] = Grid('values', {'opening': vop, 'purchased': vpp or vpl, 'pool': first},
                                {'opening': 'month', 'purchased': 'age', 'pool': 'none'})
    # value_risk: the opening book at decisions 11, 119, 299; the pool (fresh at each decision)
    # at 11; held purchased cohorts: the pool's b, aged as the purchased cohorts' values b
    vro = {g: U.grid([f'value_risk/opening/dm{d}' for d in (11, 119, 299)], [12, 120, 300], g) for g in FG}
    fp = U.fitw('value_risk/pool/dm11')
    if fp is not None and len(vpl['MIX'][0]):
        Xv, _, Bv = vpl['MIX']
        vrp = {'MIX': (Xv, np.full(len(Xv), fp['a']), fp['b'] * Bv / Bv[0])}
        vrpool = {'MIX': (np.array([0.0]), np.array([fp['a']]), np.array([fp['b']]))}
    else:
        vrp = vrpool = vro
    B['assetlib.value_risk'] = Grid('value_risk', {'opening': vro, 'purchased': purchased_grid('value_risk_p') or vrp,
                                                   'pool': vrpool},
                                    {'opening': 'month', 'purchased': 'age', 'pool': 'none'})
    # dval (inclusive of its nested attach / values of the derivative view): the opening book
    # at 0 and 300 (purchased cohorts: the same by family); the struck pool at 11 -- per
    # decision one first call on a fresh pool book (its derivative view built) and S = 2 more
    dv = {g: U.grid(['dval/opening/t0', 'dval/opening/t300'], [1, 301], g) for g in FG}
    gp = U.B.get('dval/pool11/t11', {}).get('MIX', {})
    fw, fc = gp.get('fit_warm'), gp.get('fit_cold')
    if fw and fc and not isnan(fw['a']) and not isnan(fc['a']):
        dpool = {'MIX': (np.array([0.0]), np.array([(fc['a'] + 2 * fw['a']) / 3]),
                         np.array([max((fc['b'] + 2 * fw['b']) / 3, 0.0)]))}
    else:
        dpool = dv
    B['helpers.dval'] = Grid('dval', {'opening': dv, 'purchased': dv, 'pool': dpool},
                             {'opening': 'month', 'purchased': 'month', 'pool': 'none'})
    rc = sorted([l for l in U.B if l.startswith('receipts_ccy/')], key=node_of)
    B['portfoliolib.receipts_ccy'] = Grid('receipts_ccy', {'opening': {'MIX': U.grid(rc, [node_of(l) for l in rc])}},
                                          {'opening': 'month'})
    f = U.fitw('mtm_by_netting/any')
    if f:
        B['portfoliolib.mtm_by_netting'] = Grid('mtm', {'opening': {'MIX': (np.array([0.0]), np.array([f['a']]),
                                                                            np.array([max(f['b'], 0)]))}},
                                                {'opening': 'none'})
    lo = sorted([l for l in U.B if l.startswith('expected_ladder/')], key=node_of)
    lp_ = sorted([l for l in U.B if l.startswith('expected_ladder_pool/')], key=node_of)
    B['decision.expected_ladder'] = Grid('expected_ladder', {
        'opening': {g: U.grid(lo, [node_of(l) for l in lo], g) for g in FG},
        'pool': {g: U.grid(lp_, [node_of(l) for l in lp_], g) for g in FG},
        'purchased': purchased_grid('expected_ladder_p') or {g: U.grid(lp_, [node_of(l) for l in lp_], g) for g in FG}},
        {'opening': 'month', 'pool': 'month', 'purchased': 'age' if purchased_grid('expected_ladder_p') else 'month'})
    uo = sorted([l for l in U.B if re.match(r'unit_table/\d+$', l)], key=node_of)
    up = sorted([l for l in U.B if l.startswith('unit_table_pool/')], key=node_of)
    B['decision.unit_table'] = Grid('unit_table', {
        'opening': {'MIX': U.grid(uo, [node_of(l) for l in uo])},
        'pool': {'MIX': U.grid(up, [node_of(l) for l in up])},
        'purchased': purchased_grid('unit_table_p') or {'MIX': U.grid(up, [node_of(l) for l in up])}},
        {'opening': 'month', 'pool': 'month', 'purchased': 'age' if purchased_grid('unit_table_p') else 'month'})
    sp = sorted([l for l in U.B if l.startswith('struck_pool/')], key=lambda l: int(l.split('dm')[1]))
    X, A, Bb = [], [], []
    for l in sp:
        f = U.B[l]['fit_warm']
        if f.get('points', 0) >= 2:
            X.append(int(l.split('dm')[1]) + 1)
            A.append(f['a'])
            Bb.append(max(f['b'], 0))
    if X:
        B['helpers.struck_pool'] = Grid('struck_pool', {'pool': {'MIX': (np.array(X, float), np.array(A), np.array(Bb))}},
                                        {'pool': 'month'})
    mhf = U.fitw('months_held/opening')
    if mhf:
        B['helpers.months_held'] = Grid('months_held', {c: {'MIX': (np.array([0.0]), np.array([mhf['a']]),
                                                                np.array([max(mhf['b'], 0)]))}
                                                        for c in ('opening', 'purchased', 'pool', 'other')},
                                        {c: 'none' for c in ('opening', 'purchased', 'pool', 'other')})
    rt = U.fitw('receipts_table/opening')
    if rt:
        B['assetlib.receipts'] = Grid('receipts', {'opening': {'MIX': (np.array([0.0]), np.array([rt['a']]),
                                                                       np.array([max(rt['b'], 0)]))}},
                                      {'opening': 'none'})
    # contexts: base (the market phase) and shocked (decision stresses, key rates), mean over
    # the captured nodes
    # (the capture keyed contexts by node and 'shock given'; the core passes a shock object for
    # the base context too, so the four captured are the first context built at nodes 1, 12,
    # 120, 300 -- base or shocked unknown: one unit for both)
    for kind in ('base', 'shocked'):
        v = [x['warm']['min'] for l, x in U.B.items() if l.startswith('make_context/')]
        if v:
            B[f'make_context/{kind}'] = Grid('make_context', {'other': {'MIX': (np.array([0.0]), np.array([float(np.mean(v))]),
                                                                                np.array([0.0]))}}, {'other': 'none'})
            OUT.setdefault('make_context_units', {})[kind] = dict(mean=float(np.mean(v)), n=len(v), min=min(v), max=max(v))
    return B


BENCHED = {}
# timed inside another key's direct-call unit cost (struck_pool's fit includes its nested
# reprice / take / attach): predicted 0 on their own
INCLUDED = {('assetlib.reprice', 'helpers.struck_pool'), ('assetlib.take', 'helpers.struck_pool'),
            ('assetlib.attach', 'helpers.struck_pool'), ('assetlib.values', 'helpers.dval'),
            ('assetlib.attach', 'helpers.dval')}


def decide_units():
    """Per decision: the parts (exclusive seconds per decide call) of the re-decided captured
    decisions with the full candidate pool, mean over the captured decisions; and the
    inclusive time per call against rows (held + candidates)."""
    out = {}
    for kind in ('run0_rule', 'run2_lp'):
        pts, parts, n, incl = [], defaultdict(list), 0, []
        for l, v in sorted(U.B.items()):
            if not l.startswith(f'decide/{kind}/'):
                continue
            ok = [p for p in v['points'] if 'warm' in p]
            for p in ok:
                pts.append((p['n_cand'] + p['n_held'], p['warm']['min'], p['n_cand']))
            if ok:
                full = max(ok, key=lambda p: p['n_cand'])
                n += 1
                incl.append(full['warm']['min'])
                # parts: exclusive seconds per call in the last repeat; the inclusive time is
                # the minimum over the repeats -- where the parts exceed it (the LP's solve
                # varies between repeats) they are scaled down to it and decide's own is 0
                pp = dict(full.get('parts_per_call', {}))
                own = full['warm']['min'] - sum(pp.values())
                if own < 0:
                    f = full['warm']['min'] / sum(pp.values())
                    pp = {k: v * f for k, v in pp.items()}
                    own = 0.0
                for k, s in list(pp.items()) + [('mandate.decide', own)]:
                    parts[k].append(s)
        if not pts:
            continue
        f = lsq([x[0] for x in pts], [x[1] for x in pts])
        f['points_list'] = [list(x) for x in pts]
        f['decisions_captured'] = n
        f['parts_full_pool'] = {k: dict(mean=float(np.mean(v)), min=float(np.min(v)), max=float(np.max(v)), n=len(v))
                                for k, v in parts.items()}
        f['inclusive_full_pool'] = stats(incl)
        out[kind] = f
    return out


DEC = {}


# ================================================================== unit costs: the small model

def small_model():
    """The small W1-structured model (1,000 opening packages, 120 months; runs 0 and 2):
    per (library key, component) a + b x items by least squares over its bins (exclusive
    seconds, corrected); the compiled Cells' seconds per evaluation (the run phase's residual
    over the exported twin's evaluations); the exported Cells' own seconds per evaluation,
    per Cell."""
    out = dict(lib={}, cy_per_eval={}, ex_per_eval={})
    rows = defaultdict(list)
    for r in (0, 2):
        for d in runs(f'sizes/n1000_t120_cy_r{r}_lib_1.json'):
            rec = d['instr']['records']
            for ph, pr in d['per_run'][str(r)]['phase_records'].items():
                for k, x in pr.items():
                    if not is_lib(k) or not x['calls']:
                        continue
                    v = rec.get(k, {})
                    ce = WC['self'] + WC['parent'] * v.get('wrapped_children', 0) / max(v.get('calls', 1), 1)
                    bl = has_bins_for(v, r, ph, x['calls'])
                    if bl:
                        for ph_, caller, cls, mb, ab, b in bl:
                            rows[(k, comp_of(k, caller, cls, ph))].append((b[0], b[1], b[3] - b[0] * ce))
                    else:
                        rows[(k, comp_of(k, '', None, ph))].append((x['calls'], x['items'], x['excl_s'] - x['calls'] * ce))
                    rows[(k, '*')].append((x['calls'], x['items'], x['excl_s'] - x['calls'] * ce))
    for kc, lst in rows.items():
        c = np.array([x[0] for x in lst], float)
        n = np.array([x[1] for x in lst], float)
        t = np.array([x[2] for x in lst], float)
        a, b = NAN, 0.0
        M = np.column_stack([c, n])
        if len(lst) >= 3 and np.linalg.matrix_rank(M) == 2:
            (a, b), *_ = np.linalg.lstsq(M, t, rcond=None)
        if not (a > 0 and b >= 0):
            a, b = max(t.sum(), 0.0) / c.sum(), 0.0
        out['lib']['|'.join(kc)] = dict(a=float(a), b=float(b), calls=int(c.sum()), items=int(n.sum()),
                                        seconds=float(t.sum()))
    ex_all = {}
    for r in (0, 2):
        ex = runs(f'sizes/n1000_t120_ex_r{r}_cells_1.json')
        cy = runs(f'sizes/n1000_t120_cy_r{r}_lib_1.json')
        if not ex:
            continue
        e = ex[0]
        for ph in ('run', 'report', 'market'):
            ev = sum(v['calls'] for k, v in e['per_run'][str(r)]['phase_records'].get(ph, {}).items()
                     if k.startswith('cell:'))
            res = [phase_residual(d, r, ph) for d in cy]
            if ev and res:
                out['cy_per_eval'][f'r{r}:{ph}'] = dict(per_eval=float(np.median(res)) / ev, evaluations=ev,
                                                       residual_s=float(np.median(res)))
        for k, v in e['instr']['records'].items():
            if k.startswith(('cell:', 'space:')) and v['calls']:
                o = ex_all.setdefault(k, [0, 0.0])
                o[0] += v['calls']
                o[1] += v['excl_s'] - v['calls'] * WC['self'] - v.get('wrapped_children', 0) * WC['parent']
    out['ex_per_eval'] = {k: v[1] / v[0] for k, v in ex_all.items()}
    out['ex_evaluations'] = sum(v[0] for v in ex_all.values())
    return out


SMALL = None


def top_level_calls(d, rid, ph):
    """Wrapped calls of a phase made from no other wrapped frame (each charges e_parent to the
    code outside the wrappers): from the bins where kept, else in proportion."""
    rec = d['instr']['records']
    pr = d['per_run'][str(rid)]['phase_records'].get(ph, {})
    allc = sum(v['calls'] for v in rec.values())
    allk = sum(v.get('wrapped_children', 0) for v in rec.values())
    frac = max(1.0 - allk / allc, 0.0) if allc else 1.0
    top = 0.0
    for k, v in pr.items():
        if k.startswith('__'):
            continue
        bl = has_bins_for(rec.get(k, {}), rid, ph, v['calls'])
        if bl:
            top += sum(b[5][0] for b in bl if b[1] == '')
        elif k.startswith(('cell:', 'space:')):
            continue          # a Cell's caller is another Cell or the driver: charged below
        else:
            top += v['calls'] * frac
    return top


def phase_residual(d, rid, ph):
    """Seconds of a phase outside every wrapped frame (in a 'lib' run: the Cells' own code
    and the driver), less the wrappers' charge to it (top-level calls x e_parent)."""
    r = d['per_run'][str(rid)]
    pr = r['phase_records'].get(ph, {})
    inner = sum(v['excl_s'] for k, v in pr.items() if not k.startswith('__'))
    bk = pr.get('__bookkeeping__', {}).get('excl_s', 0.0)
    return r['phases'][ph] - inner - bk - top_level_calls(d, rid, ph) * WC['parent']


# ================================================================== liabilities

def liab_units():
    cnt = RES / 'units' / 'liab_count.json'
    if not cnt.exists():
        return None
    C = jload(cnt)
    N = {int(c): v['value']['point_months'] for c, v in C['closes'].items()}
    out = dict(model_points=C.get('model_points'), policy_count=C.get('policy_count'), N=N,
               N_sens={int(c): v['sensitivities']['point_months'] for c, v in C['closes'].items()},
               actual_point_months=C['actual']['point_months'], actual_evals=C['actual']['cell_evaluations'],
               evals_value={int(c): v['value']['cell_evaluations'] for c, v in C['closes'].items()},
               evals_sens={int(c): v['sensitivities']['cell_evaluations'] for c, v in C['closes'].items()},
               spaces_value=sum(v['value']['spaces'] for v in C['closes'].values()),
               spaces_sens=sum(v['sensitivities']['spaces'] for v in C['closes'].values()),
               T_count=C['T'])
    for kind in ('cy', 'ex'):
        L = runs(f'units/liab_{kind}_*.json')
        Ls = runs(f'units/liab_n*_{kind}_1.json')
        if not L:
            continue
        xs, vs, ss, ef = [], [], [], []
        for d in L:
            for c, r in d['closes'].items():
                c = int(c)
                if N.get(c):
                    xs.append(N[c])
                    vs.append(r['value_s'])
                    ss.append(r['sensitivities_s'])
                    ef.append(r['expected_flows_s'])
        pts = out['model_points'] or 14
        act = [(d['T'] * pts, d['actual_s']) for d in L + Ls]
        mk = [(d['T'], d['market_s']) for d in L + Ls]
        out[kind] = dict(value=lsq(xs, vs), sensitivities=lsq(xs, ss),
                         expected_flows=float(np.median(ef)),
                         actual=lsq([a for a, _ in act], [b for _, b in act]),
                         actual_points=act, market_vs_T=lsq([a for a, _ in mk], [b for _, b in mk]),
                         repeats=len(L))
    return out


LIAB = None


def liab_predict(kind, T, ctx_unit, ctx_calls_liab):
    """Predicted seconds of the four liabilities components for a horizon T: closes c < T - 1
    with (c + 1) % 12 == 0, each valued over N_c point-months (counted on W1; the model points
    are the same at every size)."""
    L = LIAB.get(kind) if LIAB else None
    if not L:
        return {}
    closes = [c for c in range(-1, T - 1) if (c + 1) % 12 == 0]
    Nc = [LIAB['N'].get(c, 0) for c in closes]
    pts = LIAB['model_points'] or 14
    v, s, a = L['value'], L['sensitivities'], L['actual']
    return {
        'Liabilities: projection (Actual)': dict(pred=a['a'] + a['b'] * pts * T, calls=1, items=pts * T,
                                                 a=a['a'], b=a['b']),
        'Liabilities: valuation at a close': dict(pred=sum(v['a'] + v['b'] * n for n in Nc), calls=len(closes),
                                                  items=sum(Nc), a=v['a'], b=v['b']),
        'Liabilities: key-rate sensitivities': dict(
            pred=sum(s['a'] + s['b'] * n for n in Nc) - ctx_unit * ctx_calls_liab, calls=len(closes),
            items=sum(Nc), a=s['a'], b=s['b']),
        'Liabilities: expected flows': dict(pred=L['expected_flows'] * len(closes), calls=len(closes), items=0,
                                            a=L['expected_flows'], b=0.0),
    }


# ================================================================== read-back

def readback_units(kind):
    R = runs(f'units/readback_{kind}_*.json')
    if not R:
        return None
    n, y, c, y2 = [], [], [], []
    for d in R:
        for p in d['points']:
            n.append(p['nonzero'])
            y.append(p['limit_s'] - p['limit_lib_s'])
            c.append(p['cohorts'])
            y2.append(p['rest_s'] - p['rest_lib_s'])
    return dict(limit=lsq(n, y), rest=lsq(c, y2), repeats=len(R), points=len(n),
                files=[Path(p).name for p in files(f'units/readback_{kind}_*.json')])


RB = {}


# ================================================================== measured per component

RESID = {'market': 'Scenario path, fixings, market Cells', 'liabilities': 'Liabilities: valuation at a close',
         'opening_R': 'Opening receipts table', 'run': 'Model code in the run (Cells)',
         'report': 'Read-back: Cells (limit check and the rest)',
         'abs': 'ABS: supplier Cells (deal, node, view waterfall)'}
PHASES = ('market', 'liabilities', 'opening_R', 'run', 'report')


def instr_components(d, rid, cells_mode):
    """Seconds per component and phase from one instrumented run: exclusive seconds less the
    wrappers' cost inside the frame (e_self per call, e_parent per wrapped call made); what
    ran outside every wrapper goes to the phase's own-code component.  Also the calls and
    items of each component's keys."""
    r = d['per_run'][str(rid)]
    rec = d['instr']['records']
    comp = defaultdict(lambda: defaultdict(float))
    calls = defaultdict(lambda: defaultdict(float))
    for ph, pr in r['phase_records'].items():
        for k, v in pr.items():
            if k.startswith(('__', 'call:')):
                continue
            g = rec.get(k, {})
            kids_per = g.get('wrapped_children', 0) / g['calls'] if g.get('calls') else 0.0
            ce = WC['self'] + WC['parent'] * kids_per
            if k.startswith(('cell:', 'space:')):
                c = RESID.get(ph, 'Model code in the run (Cells)')
                comp[ph][c] += v['excl_s'] - v['calls'] * ce
                calls[c]['evaluations'] += v['calls']
                continue
            bl = has_bins_for(g, rid, ph, v['calls'])
            if bl:
                for ph_, caller, cls, mb, ab, b in bl:
                    c = comp_of(k, caller, cls, ph)
                    comp[ph][c] += b[3] - b[0] * ce
                    calls[c][k] += b[0]
                    calls[c][k + '#items'] += b[1]
            else:
                c = comp_of(k, '', None, ph)
                comp[ph][c] += v['excl_s'] - v['calls'] * ce
                calls[c][k] += v['calls']
                calls[c][k + '#items'] += v['items']
        comp[ph][RESID[ph]] += phase_residual(d, rid, ph)
    return comp, calls


def rid_first(d, rid):
    return str(d['runs'][0]) == str(rid)


def measured(plain, instr_files, rid, cells_mode):
    """Measured seconds per component: per phase, the plain runs' median phase time split in
    the instrumented runs' proportions (median over the instrumented repeats); the
    liabilities from the plain runs' own split (Actual / valuation / sensitivities / expected
    flows); load from the plain runs."""
    P = [d['per_run'][str(rid)]['phases'] for d in plain]
    pm = {ph: float(np.median([p[ph] for p in P])) for ph in PHASES}
    first = rid_first(plain[0], rid)
    load = float(np.median([d['load_s'] for d in plain])) if first else 0.0
    per = [instr_components(d, rid, cells_mode) for d in instr_files]
    out = defaultdict(float)
    check, spread = {}, defaultdict(list)
    for ph in PHASES:
        comps = set(c for x, _ in per for c in x[ph])
        med = {c: float(np.median([x[ph].get(c, 0.0) for x, _ in per])) for c in comps}
        tot = sum(med.values())
        ipt = float(np.median([d['per_run'][str(rid)]['phases'][ph] for d in instr_files]))
        check[ph] = dict(plain_s=pm[ph], instrumented_s=ipt, corrected_sum_s=tot,
                         scale=pm[ph] / tot if tot > 0 else None)
        lp = P[0].get('liab_parts') if ph == 'liabilities' else None
        if lp and pm[ph] > 0.01:
            lpm = {k: float(np.median([p['liab_parts'][k] for p in P])) for k in lp}
            ctx = med.get('Market contexts', 0.0) * (pm[ph] / tot if tot > 0 else 1.0)
            out['Liabilities: projection (Actual)'] += lpm['actual']
            out['Liabilities: valuation at a close'] += lpm['value']
            out['Liabilities: key-rate sensitivities'] += lpm['sensitivities'] - ctx
            out['Liabilities: expected flows'] += lpm['expected_flows']
            out['Market contexts'] += ctx
            continue
        f = pm[ph] / tot if tot > 0 else 0.0
        for c, s in med.items():
            out[c] += s * f
        for x, _ in per:
            for c in x[ph]:
                spread[c].append(x[ph][c])
    out['Load and bind'] += load
    calls = per[0][1] if per else {}
    total = stats([sum(p[ph] for ph in PHASES) + (d['load_s'] if first else 0.0) for p, d in zip(P, plain)])
    return dict(components=dict(out), check=check, total=total, calls=calls, phase_plain=pm, load=load,
                instr_spread={c: stats(v) for c, v in spread.items()})


# ================================================================== predicted per component

def predict_lib(d, rid):
    """Predicted seconds per component from the run's own counts: each library key's bins
    (calls, items, month, cohort age, family) x a direct-call unit cost a + b N where the key
    has one; else the small model's a + b N for (key, component)."""
    rec = d['instr']['records']
    pr = d['per_run'][str(rid)]['phase_records']
    acc = defaultdict(lambda: dict(pred=0.0, calls=0, items=0, A=0.0, Bn=0.0, src=set()))
    for ph, recs in pr.items():
        for k, v in recs.items():
            if not is_lib(k):
                continue
            g = rec.get(k, {})
            bl = has_bins_for(g, rid, ph, v['calls']) or \
                [(ph, '', None, -1, -1, [v['calls'], v['items'], v['x'], v['excl_s']] +
                  [v.get('items_by_family', {}).get(f, 0) for f in FAM])]
            for ph_, caller, cls, mb, ab, b in bl:
                c = comp_of(k, caller, cls, ph)
                ncall, n = b[0], b[1]
                if not ncall:
                    continue
                fam = b[4:4 + len(FAM)]
                if k == 'helpers.months_held' and cls is None:
                    # not binned and its items not counted by the wrapper: a cohort's packages,
                    # taken as the run's mean packages per held cohort-month (structure)
                    st_ = d['per_run'][str(rid)]['structure']
                    cls = 'opening'
                    if not n and sum(st_.get('cohorts_after', [])):
                        n = ncall * sum(st_['live_packages']) / sum(st_['cohorts_after'])
                x = acc[c]
                x['calls'] += ncall
                x['items'] += n
                if (k, caller) in INCLUDED:
                    x['src'].add('within the pool strike unit cost')
                    continue
                model = BENCHED.get(k)
                if k == 'marketlib.make_context':
                    model = BENCHED.get('make_context/base' if ph == 'market' else 'make_context/shocked')
                a = bb = NAN
                src = ''
                if model is not None and not (k == 'assetlib.values' and caller == 'helpers.dval') and cls is not None:
                    m = mb * 12 + 6 if mb >= 0 else 0
                    age = ab * 12 + 6 if ab >= 0 else 0
                    ff = [y / n for y in fam] if n and sum(fam) else None
                    a, bb = model.ab(cls, m, age, ff)
                    src = 'direct calls'
                if isnan(a) or isnan(bb):
                    s = SMALL['lib'].get(f'{k}|{c}') or SMALL['lib'].get(f'{k}|*')
                    if s is None:
                        x['src'].add('no unit cost')
                        continue
                    a, bb, src = s['a'], s['b'], 'small model'
                x['pred'] += ncall * a + n * bb
                x['A'] += ncall * a
                x['Bn'] += n * bb
                x['src'].add(src)
    # the decisions: each part per decision from the re-decided captured decisions (full pool)
    nd = sum(v['calls'] for recs in pr.values() for k, v in recs.items() if k == 'mandate.decide')
    kind = 'run2_lp' if any('highs.run' in recs for recs in pr.values()) else 'run0_rule'
    if nd and kind in DEC:
        parts = DEC[kind]['parts_full_pool']
        for c in ('Decide: rule', 'Decide: shared steps (posting, buffer, mandate objects)',
                  'Decide: LP build and extraction', 'Decide: LP solve (HiGHS)'):
            ks = [k for k in parts if comp_of(k, '', None, 'run') == c]
            if not ks:
                continue
            per = sum(parts[k]['mean'] for k in ks)
            x = acc[c]
            x['pred'], x['A'], x['Bn'] = nd * per, nd * per, 0.0
            if c == 'Decide: LP solve (HiGHS)' and x['calls']:
                x['A'] = nd * per          # per decision; the solves per decision vary
            x['src'] = {f"re-decided captured decisions ({DEC[kind]['decisions_captured']}), per decision"}
            x['per_decision'] = per
            x['decisions'] = nd
    return acc


def evaluations(cells_file, rid, ph):
    if cells_file is None:
        return None
    return {k: v['calls'] for k, v in cells_file['per_run'][str(rid)]['phase_records'].get(ph, {}).items()
            if k.startswith(('cell:', 'space:'))}


def predict_run(cfg):
    """Predicted seconds per component of one run."""
    rid = cfg['rid']
    d = cfg['counts']
    st = d['per_run'][str(rid)]['structure']
    T = d['T']
    acc = predict_lib(d, rid)
    rows = {}
    for c, x in acc.items():
        rows[c] = dict(pred=x['pred'], calls=x['calls'], items=x['items'],
                       a=x['A'] / x['calls'] if x['calls'] else NAN,
                       b=x['Bn'] / x['items'] if x['items'] else NAN,
                       src=', '.join(sorted(x['src'])))
        if 'per_decision' in x:
            rows[c].update(a=x['per_decision'], b=NAN, per_decision=True, decisions=x['decisions'])
    kind = 'ex' if cfg['exported'] else 'cy'
    first = rid_first(d, rid)
    rk = 'r2' if cfg.get('lp') else 'r0'
    # the Cells: evaluations (counted on the exported model) x cost per evaluation (small model)
    for ph, comp in (('run', 'Model code in the run (Cells)'),):
        ev = evaluations(cfg.get('cells'), rid, ph)
        if not ev:
            continue
        n = sum(ev.values())
        if kind == 'cy':
            u = SMALL['cy_per_eval'].get(f'{rk}:{ph}')
            p = n * u['per_eval'] if u else NAN
            rows[comp] = dict(pred=p, calls=n, items=0, a=u['per_eval'] if u else NAN, b=NAN,
                              src='small model, run-phase residual per evaluation')
        else:
            avg = float(np.mean(list(SMALL['ex_per_eval'].values()))) if SMALL['ex_per_eval'] else NAN
            miss = sum(cnt for k, cnt in ev.items() if k not in SMALL['ex_per_eval'])
            p = sum(cnt * SMALL['ex_per_eval'].get(k, avg) for k, cnt in ev.items())
            rows[comp] = dict(pred=p, calls=n, items=0, a=p / n if n else NAN, b=NAN,
                              src=f'small model, own seconds per evaluation of each Cell ({miss} evaluations of Cells it lacks at the mean)')
    rb = RB.get(kind)
    if rb:
        lv, co = st['live_packages'], st['cohorts_after']
        p = sum(rb['limit']['a'] + rb['limit']['b'] * x for x in lv) + sum(rb['rest']['a'] + rb['rest']['b'] * x for x in co)
        rows['Read-back: Cells (limit check and the rest)'] = dict(
            pred=p, calls=len(lv), items=float(np.sum(lv)), a=rb['limit']['a'] + rb['rest']['a'], b=rb['limit']['b'],
            src='direct calls at sample months (limit check vs packages, the rest vs cohorts)')
    if first:
        mc = BENCHED.get('make_context/shocked')
        cu = float(mc.g['other']['MIX'][1][0]) if mc else 0.0
        pr = d['per_run'][str(rid)]['phase_records']
        cl = pr.get('liabilities', {}).get('marketlib.make_context', {}).get('calls', 0)
        for c, x in liab_predict(kind, T, cu, cl).items():
            rows[c] = dict(pred=x['pred'], calls=x['calls'], items=x['items'], a=x['a'], b=x['b'],
                           src='direct calls at 7 closes (Actual: 3 sizes), fit vs point-months')
        mk = SIZEFIT.get(kind, {}).get('market_resid')
        if mk and not isnan(mk['a']):
            lib = rows.get('Scenario path, fixings, market Cells', {}).get('pred', 0.0)
            rows['Scenario path, fixings, market Cells'] = dict(
                pred=mk['a'] + mk['b'] * T + lib, calls=T, items=0, a=mk['a'], b=mk['b'],
                src='other sizes, own code fit vs months (+ fixings, small model)')
        ld = SIZEFIT.get(kind, {}).get('load')
        if ld and not isnan(ld['a']):
            rows['Load and bind'] = dict(pred=ld['a'] + ld['b'] * st['opening_npkg'], calls=1, items=st['opening_npkg'],
                                         a=ld['a'], b=ld['b'], src='other sizes, fit vs opening packages')
    return rows


SIZEFIT = {}
SIZES = ('n2500_t600', 'n5000_t240', 'n1000_t120')


def size_fits(exclude=None):
    """Load and bind vs opening packages, and the market phase's own code vs months, fitted on
    the sizes other than the one predicted (W1 is never in the fit)."""
    out = {}
    for kind, mode in (('cy', 'lib_1'), ('ex', 'cells_1')):
        ld, mk = [], []
        for s in SIZES:
            if s == exclude:
                continue
            for r in (0, 2):
                pl = runs(f'sizes/{s}_{kind}_r{r}_plain_*.json')
                ins = runs(f'sizes/{s}_{kind}_r{r}_{mode}.json')
                if not pl:
                    continue
                n = pl[0]['per_run'][str(r)]['structure']['opening_npkg']
                for d in pl:
                    ld.append((n, d['load_s']))
                if ins:
                    d = ins[0]
                    pm = float(np.median([x['per_run'][str(r)]['phases']['market'] for x in pl]))
                    comp, _ = instr_components(d, r, kind == 'ex')
                    tot = sum(comp['market'].values())
                    own = comp['market'].get('Scenario path, fixings, market Cells', 0.0)
                    lib_fix = sum(v['excl_s'] for k, v in d['per_run'][str(r)]['phase_records']['market'].items()
                                  if k == 'marketlib.fixings')
                    mk.append((d['T'], pm * (own - lib_fix) / tot if tot else NAN))
        out[kind] = dict(load=lsq([a for a, _ in ld], [b for _, b in ld]) if ld else None,
                         market_resid=lsq([a for a, _ in mk], [b for _, b in mk]) if mk else None,
                         load_points=ld, market_points=mk, excluded=exclude)
    return out


# ================================================================== expected counts (structure)

def expected_counts(st, path_cached=False):
    """Calls of each component's main library function as the model's structure says: from
    the cohorts held before (B_t = qty(t - 1)) and after (A_t = qty(t)) each month, the
    decisions, the stresses, the shared opening cohort (its valuations are Path Cells, once
    per path), the supplied-row cohorts (no derivative legs)."""
    if 'ids_before' not in st:
        return {}
    B = [set(x) for x in st['ids_before']]
    A = [set(x) for x in st['ids_after']]
    months = list(range(st['v0'], st['last'] + 1))
    D = sorted(st['decisions'])
    sh, fl, dv = set(st['shared_ids']), set(st['flow_ids']), set(st['deriv_ids'])
    S = st['stresses']
    U = [b | a for b, a in zip(B, A)]
    held = [B[months.index(t)] for t in D]
    e = {}
    # values: once per (cohort held before month t, month): vals(t) / value_pre(t) read
    # val(d, t); the opening cohort's are Path Cells (once per path); a cohort bought in month
    # t is valued through the pool at the decision, not again in t
    e['Monthly valuation of the book'] = sum(len(b - sh) for b in B) + \
        (0 if path_cached else sum(1 for b in B if b & sh))
    e['Receipts per cohort per month'] = sum(len(b) for b in B)
    e['Held cohorts: valuation with risk'] = sum(len(h - sh) for h in held) + \
        (0 if path_cached else sum(1 for h in held if h & sh))
    e['Unit tables'] = sum(len(h) + 1 for h in held)
    e['Decide: shared steps (posting, buffer, mandate objects)'] = len(D)
    e['Decide: rule'] = len(D)
    e['Candidate pool: strike and valuation'] = 0 if path_cached else len(D)
    # helpers.dval (stressed derivative values; the monthly margin reads val(d, t).pvd): at a
    # decision, S stresses per held cohort twice (the unit table's stressed margin, unit_dvd,
    # and the buffer's stressed margin, stress_dmtm), and the pool's base and S stresses
    e['Derivative valuation (margin, stresses)'] = sum(2 * S * len(h - fl) for h in held) + len(D) * (S + 1)
    return e


MAINKEY = {
    'Monthly valuation of the book': 'assetlib.values',
    'Receipts per cohort per month': 'portfoliolib.receipts_ccy',
    'Held cohorts: valuation with risk': 'assetlib.value_risk',
    'Unit tables': 'decision.unit_table',
    'Decide: shared steps (posting, buffer, mandate objects)': 'mandate.decide',
    'Decide: rule': 'rule.decide',
    'Candidate pool: strike and valuation': 'helpers.struck_pool',
    'Derivative valuation (margin, stresses)': 'helpers.dval',
    'Collateral and netting': 'portfoliolib.mtm_by_netting',
    'Expected ladders': 'decision.expected_ladder',
    'Market contexts': 'marketlib.make_context',
    'Decide: LP solve (HiGHS)': 'highs.run',
    'Decide: LP build and extraction': 'lp.model_build',
    'Trade application': 'portfoliolib.apply',
    'Cohort creation and merging': 'assetlib.receipts',
    'Opening receipts table': 'assetlib.receipts',
    'Read-back: library': 'portfoliolib.mtm_by_netting',
    'Plan checks': 'plancheck.check_shapes',
    'Funding sale': 'portfoliolib.funding_sale',
    'Haircut clock (months held)': 'helpers.months_held',
}


# ================================================================== one run's table

def analyse(tag, plain, instr_files, rid, exported, cells=None, lp=False, path_cached=False):
    if not plain or not instr_files:
        return None
    meas = measured(plain, instr_files, rid, exported)
    cfg = dict(rid=rid, counts=instr_files[0], cells=cells, exported=exported, lp=lp)
    pred = predict_run(cfg)
    st = instr_files[0]['per_run'][str(rid)]['structure']
    if 'ids_before' not in st:
        for d in [cells] + plain:
            if d and 'ids_before' in d['per_run'][str(rid)]['structure']:
                st = d['per_run'][str(rid)]['structure']
                break
    exp = expected_counts(st, path_cached)
    rows = []
    for c in CNAMES:
        m = meas['components'].get(c, 0.0)
        p = pred.get(c, {})
        obs = meas['calls'].get(c, {})
        mk = MAINKEY.get(c)
        if mk and obs.get(mk):
            ocalls, items = obs[mk], obs.get(mk + '#items', 0) / obs[mk]
            okey = mk
        else:
            ocalls = p.get('calls')
            items = p['items'] / p['calls'] if p.get('calls') and p.get('items') else None
            okey = None
        if not m and not p.get('pred'):
            continue
        pv = p.get('pred', NAN)
        rows.append(dict(component=c, unit=UNIT[c], a=p.get('a'), b=p.get('b'), per_decision=p.get('per_decision', False),
                         calls_observed=ocalls, calls_expected=exp.get(c), counted_key=okey,
                         items_per_call=items, predicted_s=pv, measured_s=m,
                         diff_s=(m - pv) if not isnan(pv) else None,
                         diff_pct=100.0 * (m - pv) / m if m and not isnan(pv) else None,
                         unit_cost_source=p.get('src', 'none'),
                         instr_spread=meas['instr_spread'].get(c)))
    ptot = sum(r['predicted_s'] for r in rows if not isnan(r['predicted_s']))
    mtot = meas['total']['median']
    return dict(tag=tag, run=rid, exported=exported, rows=rows, predicted_total_s=ptot,
                measured_total=meas['total'], measured_components_sum_s=sum(r['measured_s'] for r in rows),
                residual_s=mtot - ptot, residual_pct=100.0 * (mtot - ptot) / mtot,
                abs_residual_sum_s=sum(abs(r['diff_s']) for r in rows if r['diff_s'] is not None),
                instrumentation_check=meas['check'], phase_plain=meas['phase_plain'],
                structure=dict(months=st['months'], decisions=len(st['decisions']),
                               cohort_months=sum(st['cohorts_after']), package_months=sum(st['live_packages']),
                               opening_npkg=st['opening_npkg'], T=instr_files[0]['T']),
                flags=[r['component'] for r in rows if r['diff_pct'] is not None and abs(r['diff_pct']) > 20
                       and abs(r['diff_s'] or 0) >= 0.05],
                _st=st)


# ================================================================== scaling formula

DRIVER = {
    'Load and bind': 'run', 'Scenario path, fixings, market Cells': 'month', 'Market contexts': 'month',
    'Liabilities: projection (Actual)': 'point_month', 'Liabilities: valuation at a close': 'liab_N',
    'Liabilities: key-rate sensitivities': 'liab_N', 'Liabilities: expected flows': 'close',
    'Opening receipts table': 'opening_package',
    'Candidate pool: strike and valuation': 'decision', 'Held cohorts: valuation with risk': 'decision',
    'Unit tables': 'decision', 'Expected ladders': 'decision', 'Decide: rule': 'decision',
    'Decide: shared steps (posting, buffer, mandate objects)': 'decision',
    'Decide: LP build and extraction': 'decision', 'Decide: LP solve (HiGHS)': 'decision',
    'Cohort creation and merging': 'decision', 'Plan checks': 'month', 'Trade application': 'month',
    'Funding sale': 'month', 'Other library': 'month', 'Model code in the run (Cells)': 'month',
    'Read-back: library': 'month',
}
SPLIT = ('Monthly valuation of the book', 'Derivative valuation (margin, stresses)',
         'Receipts per cohort per month', 'Collateral and netting',
         'Read-back: Cells (limit check and the rest)')


def drivers(st, T):
    pts = (LIAB or {}).get('model_points') or 14
    closes = [c for c in range(-1, T - 1) if (c + 1) % 12 == 0]
    return dict(run=1.0, month=float(st['months']), point_month=float(pts * T),
                liab_N=float(sum((LIAB or {}).get('N', {}).get(c, 0) for c in closes)),
                close=float(len(closes)), opening_package=float(st['opening_npkg']),
                decision=float(len(st['decisions'])), cohort_month=float(sum(st['cohorts_after'])),
                package_month=float(sum(st['live_packages'])))


def scaling(tab):
    """Seconds per unit of each driver: W1's predicted component seconds over W1's quantity
    of the driver (the per-call part of the monthly components per cohort-month, their
    per-package part per package-month)."""
    st = tab['_st']
    dv = drivers(st, tab['structure']['T'])
    sec = defaultdict(float)
    for r in tab['rows']:
        c, p = r['component'], r['predicted_s']
        if isnan(p):
            continue
        if c in SPLIT and r['calls_observed'] and not isnan(r['a']):
            fixed = min(r['a'] * r['calls_observed'], p)
            sec['month' if c.startswith('Read-back') else 'cohort_month'] += fixed
            sec['package_month'] += p - fixed
        else:
            sec[DRIVER.get(c, 'month')] += p
    return {k: dict(seconds=v, quantity=dv[k], per_unit=v / dv[k] if dv[k] else None) for k, v in sec.items()}


def apply_scaling(coef, st, T):
    dv = drivers(st, T)
    return sum(c['per_unit'] * dv[k] for k, c in coef.items() if c['per_unit'] is not None)


# ================================================================== tables

def fs(x, nd=2):
    return '-' if isnan(x) else f'{x:.{nd}f}'


def ft(x):
    """A unit cost in readable units."""
    if isnan(x):
        return '-'
    if x == 0:
        return '0'
    ax = abs(x)
    if ax >= 1:
        return f'{x:.2f} s'
    if ax >= 1e-3:
        return f'{x * 1e3:.2f} ms'
    if ax >= 1e-6:
        return f'{x * 1e6:.2f} µs'
    return f'{x * 1e9:.0f} ns'


def fn(x):
    if isnan(x):
        return '-'
    if isinstance(x, float) and x != int(x) and abs(x) < 100:
        return f'{x:.1f}'
    return f'{int(round(x)):,}'


def table_md(t, title):
    mt = t['measured_total']
    L = [f'### {title}', '',
         f"Measured (plain runs, load included): min {fs(mt['min'])} s, median {fs(mt['median'])} s, "
         f"max {fs(mt['max'])} s ({mt['n']} repeats, spread {fs(mt['spread_pct'], 0)} %). "
         f"Predicted {fs(t['predicted_total_s'])} s. Residual {fs(t['residual_s'])} s "
         f"({fs(t['residual_pct'], 1)} % of the median); sum of absolute component differences "
         f"{fs(t['abs_residual_sum_s'])} s.", '',
         '| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |',
         '|---|---|---|---|---|---|---|---|---|']
    for r in sorted(t['rows'], key=lambda r: -max(r['measured_s'], 0 if isnan(r['predicted_s']) else r['predicted_s'])):
        ce = fn(r['calls_expected']) if r['calls_expected'] is not None else '-'
        flag = ' (!)' if r['component'] in t['flags'] else ''
        a = ft(r['a']) + (' per decision' if r.get('per_decision') else '')
        L.append(f"| {r['component']}{flag} | {r['unit']} | {a} | {ft(r['b'])} | "
                 f"{fn(r['calls_observed'])} / {ce} | {fn(r['items_per_call'])} | {fs(r['predicted_s'])} | "
                 f"{fs(r['measured_s'])} | {fs(r['diff_s'])} ({fs(r['diff_pct'], 0)} %) |")
    L.append(f"| **Total** | | | | | | **{fs(t['predicted_total_s'])}** | **{fs(mt['median'])}** | "
             f"**{fs(t['residual_s'])} ({fs(t['residual_pct'], 1)} %)** |")
    L.append('')
    return '\n'.join(L)


# ================================================================== side measurements

def side():
    """The garbage collector's seconds, hot loop vs flushed caches, the modelx machinery
    (tiny model), the liabilities per Cell evaluation, in-run vs direct-call cost per call."""
    o = {}
    g = {}
    for f in files('full/*_gc_*.json') + files('sizes/*_gc_*.json'):
        d = jload(f)
        g[Path(f).name] = {r: dict(phases={k: v for k, v in x['phases'].items() if isinstance(v, float)},
                                   gc=x['phases'].get('gc')) for r, x in d['per_run'].items()}
    o['gc'] = g
    c = RES / 'units' / 'cold_w1.raw.json'
    if c.exists():
        C = json.load(open(c))
        rows = []
        for x in C['calls']:
            if 'error' in x or '0' not in x['per_call']:
                continue
            h = x['per_call']['0']['min']
            rows.append(dict(function=x['function'], cls=x['cls'], month_block=x['month_block'], npkg=x['npkg'],
                             hot_s=h, **{f'flushed_{mb}MB_s': x['per_call'][mb]['min'] for mb in x['per_call'] if mb != '0'}))
        o['cold'] = rows
    t = {}
    for kind in ('exported', 'compiled'):
        R_ = runs(f'units/tiny_{kind}_*.json')
        if not R_:
            continue
        acc = defaultdict(list)
        for d in R_:
            for n, cs in d['cases'].items():
                for k, v in cs.items():
                    if k.endswith('_s'):
                        acc[(n, k)].append(min(v))
        t[kind] = {f'{n}:{k}': float(np.median(v)) for (n, k), v in acc.items()}
    o['tiny'] = t
    if LIAB:
        ev = LIAB['actual_evals'] + sum(LIAB['evals_value'].values()) + sum(LIAB['evals_sens'].values())
        o['liab_evaluations'] = ev
    return o


def in_run_vs_hot(d, rid):
    """Per library function and cohort class: in-run exclusive seconds per call (corrected)
    against the direct-call (hot loop) unit cost at the same calls."""
    rec = d['instr']['records']
    out = []
    for key in ('assetlib.values', 'portfoliolib.receipts_ccy', 'portfoliolib.mtm_by_netting',
                'marketlib.make_context', 'assetlib.value_risk', 'decision.expected_ladder', 'decision.unit_table'):
        g = rec.get(key)
        if not g or 'bins' not in g:
            continue
        agg = defaultdict(lambda: [0, 0, 0.0, 0.0])
        kp = g.get('wrapped_children', 0) / g['calls']
        model = BENCHED.get(key) or BENCHED.get('make_context/shocked')
        for ph, caller, cls, mb, ab, b in key_bins(g, rid):
            if caller not in ('',) or ph != 'run':
                continue
            n = b[1]
            fam = b[4:4 + len(FAM)]
            ff = [y / n for y in fam] if n and sum(fam) else None
            a, bb = model.ab(cls, mb * 12 + 6 if mb >= 0 else 0, ab * 12 + 6 if ab >= 0 else 0, ff)
            x = agg[cls]
            x[0] += b[0]
            x[1] += n
            x[2] += b[3] - b[0] * (WC['self'] + kp * WC['parent'])
            x[3] += b[0] * a + n * bb
        for cls, x in agg.items():
            if x[0] and x[3] > 0:
                out.append(dict(function=key, cls=cls, calls=x[0], items_per_call=x[1] / x[0],
                                in_run_per_call_s=x[2] / x[0], hot_per_call_s=x[3] / x[0], ratio=x[2] / x[3],
                                in_run_s=x[2], hot_s=x[3]))
    return out


# ================================================================== main

# ================================================================== W1 with ABS

ABS_ROWS = [
    ('ABS: loan kernel', 'per call (a deal on the realised path, or a node: its live loans x views); item = loan x view x month projected'),
    ('ABS: supplier Cells (deal, node, view waterfall)', 'per Cell evaluation (waterfall: per view x month x tranche)'),
    ('ABS: tranche leg books', 'per view read at a node (4 tranches)'),
    ('ABS: tranche valuation (leg kernel)', 'per view read at a node'),
    ('ABS: spread risk at risk nodes', 'per risk node'),
    ('ABS: spread calibration', 'per deal'),
    ('ABS: market contexts of the views', 'per context'),
    ('ABS: other library', 'per call'),
]
CORE_PHASE = {'Load and bind': 'load', 'market': 'Market (path, fixings, contexts)',
              'liabilities': 'Liabilities (Actual, valuations, sensitivities)',
              'run': 'Portfolio run (as W1, plus the supplied rows)', 'report': 'Read-back (month_row)'}


def as_full(d, rid):
    """An abs_run.py result in full_run.py's shape (one run)."""
    return dict(runs=[rid], T=d['T'], load_s=d['load_s'], instr=d.get('instr'),
                per_run={str(rid): dict(phases=d['phases'], phase_records=d.get('phase_records', {}),
                                        structure={})})


def abs_units():
    """The loan kernel's direct-call fits (units_abs.py): deal runs a + c x loan-months; node
    runs a + c1 x loan-months + c2 x loan-view-months; the leg book and valuation per call."""
    p = RES / 'abs' / 'units_abs.raw.json'
    if not p.exists():
        return None
    u = json.load(open(p))
    # refit without weights: the run's calls are large (about 130,000 loan-months each), so
    # the large points should carry the fit; the 1 / t weighting of units_abs.py lets the
    # one- and ten-loan points (a different cost per loan: chunks of 256 loans, prepayment
    # keys shared by more loans in a larger call) pull the slope up
    fits = {}
    for kind in ('deal', 'node'):
        P_ = [p for c in u['calls'] if c['kind'] == kind for p in c['points']]
        if not P_:
            continue
        X = np.array([[1.0, p['loan_months']] + ([] if kind == 'deal' else [p['loan_view_months']])
                      for p in P_])
        t = np.array([p['t']['min'] for p in P_])
        coef, *_ = np.linalg.lstsq(X, t, rcond=None)
        rel = (X @ coef - t) / t
        big = np.array([p['n'] >= 100 for p in P_])
        fits[kind] = dict(coef=[float(c) for c in coef], points=len(t),
                          r2=float(1 - ((X @ coef - t) ** 2).sum() / ((t - t.mean()) ** 2).sum()),
                          max_rel_resid_100_loans_or_more=float(np.abs(rel[big]).max()) if big.any() else None,
                          max_rel_resid_all=float(np.abs(rel).max()),
                          weighted_fit_units_abs=u.get('fits', {}).get(kind))
    out = dict(fits=fits,
               calls=[dict(kind=c['kind'], views=c['views'], v0=c['v0'], loans=c['loans'],
                           points=[(q['n'], q['loan_months'], q['t']['min']) for q in c['points']])
                      for c in u['calls']])
    out['book'] = u['book']['min'] if u.get('book') else None
    out['value'] = u['value']['min'] if u.get('value') else None
    return out


def loan_kernel_predict(rec, UA):
    """Predicted seconds of the loan kernel from the run's split of its calls (instr: the
    family slots carry deal runs / one-view node runs / several-view node runs)."""
    f = rec.get('items_by_family', {})
    fd, fn = UA['fits'].get('deal'), UA['fits'].get('node')
    if not f or not fd or not fn:
        return None
    dc, dlm, n1c, n1lm, nmc, nmlm, nmlvm = (f.get(x, 0) for x in FAM[:7])
    ad, cd = fd['coef']
    an, c1, c2 = fn['coef']
    parts = dict(deal=dc * ad + dlm * cd, node_one_view=n1c * an + n1lm * (c1 + c2),
                 node_several_views=nmc * an + nmlm * c1 + nmlvm * c2)
    return dict(pred=sum(parts.values()), parts=parts, fixed=dc * ad + (n1c + nmc) * an,
                deal_calls=dc, node_calls=n1c + nmc,
                risk_node_calls=nmc, loan_months=dlm + n1lm + nmlm, loan_view_months=dlm + n1lm + nmlvm)


def abs_small():
    """The small W1-ABS model (T = 48, 12-loan deals): compiled supplier seconds per Cell
    evaluation (the abs phase's residual over the exported twin's evaluations), and per-call
    seconds of the supplier's library keys."""
    ex = runs('abs/small_ex_supplier_cells.json')
    cy = [as_full(d, d['run']) for d in runs('abs/small_cy_supplier_lib_*.json')]
    if not ex or not cy:
        return None
    e = ex[0]
    ev = sum(v['calls'] for k, v in e['phase_records']['abs'].items() if k.startswith(('cell:', 'space:')))
    res = [phase_residual(d, d['runs'][0], 'abs') for d in cy]
    lib = defaultdict(lambda: [0, 0.0])
    for d in cy:
        for k, v in d['per_run'][str(d['runs'][0])]['phase_records']['abs'].items():
            if is_lib(k):
                g = d['instr']['records'].get(k, {})
                kp = g.get('wrapped_children', 0) / g['calls'] if g.get('calls') else 0
                lib[k][0] += v['calls']
                lib[k][1] += v['excl_s'] - v['calls'] * (WC['self'] + kp * WC['parent'])
    return dict(evaluations=ev, residual=stats(res), per_eval=float(np.median(res)) / ev if ev else None,
                lib={k: dict(calls=v[0], per_call=v[1] / v[0]) for k, v in lib.items()})


def abs_table(r, w1tab):
    plain = runs(f'abs/w1abs_cy_r{r}_plain_*.json')
    lib = runs(f'abs/w1abs_cy_r{r}_lib_*.json')
    if not plain or not lib:
        return None
    exs = runs('abs/w1abs_ex_supplier_cells.json')
    UA, SA = abs_units(), abs_small()
    P = [as_full(d, r) for d in plain]
    L = [as_full(d, r) for d in lib]
    ph_all = ('market', 'liabilities', 'abs', 'run', 'report')
    pm = {ph: float(np.median([d['phases'][ph] for d in plain])) for ph in ph_all}
    load = float(np.median([d['load_s'] for d in plain]))
    per = [instr_components(d, r, False) for d in L]
    meas = defaultdict(float)
    calls = per[0][1]
    for ph in ph_all:
        comps = set(c for x, _ in per for c in x[ph])
        med = {c: float(np.median([x[ph].get(c, 0.0) for x, _ in per])) for c in comps}
        tot = sum(med.values())
        if ph == 'abs':
            for c, v in med.items():
                meas[c] += v * pm[ph] / tot
        else:
            meas[CORE_PHASE[ph]] += pm[ph]
    meas['Load and bind (W1-ABS inputs bound)'] = load
    # predicted: ABS rows from direct calls and the small model; the core's phases as W1's
    pred = {}
    recs = L[0]['per_run'][str(r)]['phase_records']['abs']
    st = plain[0]['structure']
    lk = loan_kernel_predict(recs['abs.loans'], UA) if UA and 'abs.loans' in recs else None
    if lk:
        x = recs['abs.loans']
        pred['ABS: loan kernel'] = dict(pred=lk['pred'], calls=x['calls'], items=lk['loan_view_months'],
                                        a=lk['fixed'] / x['calls'],
                                        b=(lk['pred'] - lk['fixed']) / lk['loan_view_months'],
                                        src='direct calls (captured deal and node runs, loans cut to 1-1,000)',
                                        detail=lk)
    for k, c, u in (('abs.legbook', 'ABS: tranche leg books', 'book'),
                    ('abs.legkernel.value', 'ABS: tranche valuation (leg kernel)', 'value')):
        if k in recs and UA and UA.get(u):
            pred[c] = dict(pred=recs[k]['calls'] * UA[u], calls=recs[k]['calls'], items=0, a=UA[u], b=NAN,
                           src='direct calls (captured)')
    if SA:
        for k, x in recs.items():
            if not is_lib(k):
                continue
            c = comp_of(k, '', None, 'abs')
            if c in pred or c == 'ABS: loan kernel':
                continue
            s = SA['lib'].get(k)
            if k == 'marketlib.make_context' and BENCHED.get('make_context/shocked'):
                u, src = float(BENCHED['make_context/shocked'].g['other']['MIX'][1][0]), 'direct calls'
            elif s:
                u, src = s['per_call'], 'small model per call'
            else:
                continue
            y = pred.setdefault(c, dict(pred=0.0, calls=0, items=0, a=NAN, b=NAN, src=src))
            y['pred'] += x['calls'] * u
            y['calls'] += x['calls']
            y['a'] = y['pred'] / y['calls']
        if exs and SA.get('per_eval'):
            ev = sum(v['calls'] for k, v in exs[0]['phase_records']['abs'].items() if k.startswith(('cell:', 'space:')))
            pred['ABS: supplier Cells (deal, node, view waterfall)'] = dict(
                pred=ev * SA['per_eval'], calls=ev, items=0, a=SA['per_eval'], b=NAN,
                src='small model (T = 48), compiled residual per evaluation')
    # the core's phases predicted as W1's run r
    if w1tab:
        grp = defaultdict(float)
        for row in w1tab['rows']:
            c = row['component']
            if isnan(row['predicted_s']):
                continue
            if c == 'Load and bind':
                continue
            g = ('market' if c in ('Scenario path, fixings, market Cells', 'Market contexts') else
                 'liabilities' if c.startswith('Liabilities') else
                 'report' if c.startswith('Read-back') else 'run')
            if c == 'Opening receipts table':
                g = 'run'
            grp[g] += row['predicted_s']
        for g, v in grp.items():
            pred[CORE_PHASE[g]] = dict(pred=v, calls=None, items=0, a=NAN, b=NAN, src=f'W1 run {r} (no ABS), predicted')
    # expected counts: one realised-path run per deal and one run per node (a deal's month at
    # which its tranches are valued; nodes counted as the exported twin's Node.run evaluations);
    # one leg book and one valuation per Node.book evaluation (a node's base view, and each
    # rate view at a risk node)
    pd_ = st['per_deal']
    nv = st['rate_views']
    evx = {}
    if exs:
        for k, v in exs[0]['phase_records']['abs'].items():
            if k.startswith('cell:Path.Supplier.Deal.Node.') and k.count('.') == 4:
                evx[k.split('.')[-1]] = v['calls']
    nodes = evx.get('run')
    risk = recs.get('assetlib.value_risk', {}).get('calls')
    exp = {}
    if nodes is not None:
        exp['ABS: loan kernel'] = len(pd_) + nodes
    if evx.get('book') is not None:
        exp['ABS: tranche leg books'] = evx['book']
        exp['ABS: tranche valuation (leg kernel)'] = evx['book']
    if risk is not None:
        exp['ABS: spread risk at risk nodes'] = risk
    rows = []
    unit = dict(ABS_ROWS)
    order = [c for c, _ in ABS_ROWS] + ['Load and bind (W1-ABS inputs bound)'] + [CORE_PHASE[g] for g in ('market', 'liabilities', 'run', 'report')]
    mk = {'ABS: loan kernel': 'abs.loans', 'ABS: tranche leg books': 'abs.legbook',
          'ABS: tranche valuation (leg kernel)': 'abs.legkernel.value', 'ABS: spread calibration': 'abs.legkernel.calibrate',
          'ABS: spread risk at risk nodes': 'assetlib.value_risk', 'ABS: market contexts of the views': 'marketlib.make_context'}
    for c in order:
        m = meas.get(c, 0.0)
        p = pred.get(c, {})
        if not m and not p:
            continue
        o = calls.get(c, {})
        oc = o.get(mk.get(c, ''), p.get('calls'))
        if c.startswith('ABS: supplier Cells'):
            oc = p.get('calls')
        if c in ('ABS: spread risk at risk nodes', 'ABS: market contexts of the views', 'ABS: spread calibration') \
                and p.get('pred') is not None and oc:
            p = dict(p, a=p['pred'] / oc)      # all its keys' seconds per call of the main key
        it = (o.get(mk[c] + '#items', 0) / oc) if c in mk and oc else None
        if c == 'ABS: loan kernel' and 'abs.loans' in recs:
            it = recs['abs.loans']['x'] / recs['abs.loans']['calls']
        pv = p.get('pred', NAN)
        rows.append(dict(component=c, unit=unit.get(c, 'per run' if 'Load' in c else 'phase (see the W1 table)'),
                         a=p.get('a'), b=p.get('b'), calls_observed=oc, calls_expected=exp.get(c),
                         items_per_call=it, predicted_s=pv, measured_s=m,
                         diff_s=(m - pv) if not isnan(pv) else None,
                         diff_pct=100.0 * (m - pv) / m if m and not isnan(pv) else None,
                         unit_cost_source=p.get('src', 'none'), per_decision=False))
    if 'Load and bind (W1-ABS inputs bound)' not in pred:
        for row in rows:
            if row['component'].startswith('Load'):
                row['unit_cost_source'] = 'not predicted (loads the exported W1-ABS to bind)'
    total = stats([sum(d['phases'][ph] for ph in ph_all) + d['load_s'] for d in plain])
    ptot = sum(x['predicted_s'] for x in rows if not isnan(x['predicted_s']))
    return dict(tag=f'w1abs_r{r}', run=r, rows=rows, predicted_total_s=ptot, measured_total=total,
                residual_s=total['median'] - ptot, residual_pct=100 * (total['median'] - ptot) / total['median'],
                abs_residual_sum_s=sum(abs(x['diff_s']) for x in rows if x['diff_s'] is not None),
                phase_plain=pm, load=load, structure=dict(deals=st['deals'], nodes=nodes, risk_nodes=risk,
                                                          rate_views=nv, node_book_evaluations=evx.get('book'),
                                                          loans=sum(x['loans'] or 0 for x in pd_.values())),
                loan_kernel=pred.get('ABS: loan kernel', {}).get('detail'),
                abs_units=UA, abs_small=SA,
                abs_phase=stats([d['phases']['abs'] for d in plain]),
                flags=[x['component'] for x in rows if x['diff_pct'] is not None and abs(x['diff_pct']) > 20
                       and abs(x['diff_s'] or 0) >= 0.05])


def main():
    global WC, U, SMALL, BENCHED, DEC, LIAB, RB, SIZEFIT
    WC = wrapper_cost()
    U = Units()
    OUT['direct_call_runs'] = dict(files=U.files, spread_between_runs=U.repeat_spread)
    fq = defaultdict(list)
    for lab, rec in U.B.items():
        fam = lab.split('/')[0]
        groups = [rec] if 'fit_warm' in rec else [g for g in rec.values() if isinstance(g, dict) and 'fit_warm' in g]
        for g in groups[:1]:                       # the mix (first group)
            f = g['fit_warm']
            if f.get('points', 0) >= 3 and f.get('r2') is not None:
                fq[fam].append((f['r2'], f['max_rel_resid'], f['points']))
    OUT['direct_call_fit_quality'] = {
        k: dict(fits=len(v), r2_min=min(x[0] for x in v), r2_median=float(np.median([x[0] for x in v])),
                worst_rel_resid=max(x[1] for x in v), median_worst_rel_resid=float(np.median([x[1] for x in v])))
        for k, v in sorted(fq.items())}
    BENCHED = build_benched()
    DEC = decide_units()
    SMALL = small_model()
    LIAB = liab_units()
    RB = {k: readback_units(k) for k in ('cy', 'ex')}
    SIZEFIT = size_fits()
    OUT.update(wrapper_cost=WC, decide_units=DEC, liab_units=LIAB, readback_units=RB, size_fits=SIZEFIT,
               small_model=dict(cy_per_eval=SMALL['cy_per_eval'], ex_cells=len(SMALL['ex_per_eval']),
                                ex_evaluations=SMALL.get('ex_evaluations'), lib=SMALL['lib']))
    T, md = {}, []

    def keep(name, t, title):
        if t is None:
            return
        T[name] = t
        md.append(table_md(t, title))

    for r, lp in ((0, False), (2, True)):
        cells = runs(f'full/w1_ex_r{r}_cells_1.json')
        cells = cells[0] if cells else None
        keep(f'w1_r{r}_compiled', analyse(f'w1_r{r}_compiled', runs(f'full/w1_cy_r{r}_plain_*.json'),
                                          runs(f'full/w1_cy_r{r}_lib_*.json'), r, False, cells=cells, lp=lp),
             f"W1 run {r} ({'LP' if lp else 'rule'}), compiled")
        if cells:
            keep(f'w1_r{r}_exported', analyse(f'w1_r{r}_exported', runs(f'full/w1_ex_r{r}_plain_*.json'), [cells],
                                              r, True, cells=cells, lp=lp),
                 f"W1 run {r} ({'LP' if lp else 'rule'}), exported (pure Python)")
    tc = runs('full/trial_ex_cells_1.json')
    tc = tc[0] if tc else None
    for r in (15, 16):
        keep(f'trial_r{r}_compiled', analyse(f'trial_r{r}_compiled', runs('full/trial_cy_plain_*.json'),
                                             runs('full/trial_cy_lib_*.json'), r, False, cells=tc, lp=True,
                                             path_cached=(r == 16)),
             f"Bermuda trial proxy, run {r}{' after run 15 (the trial)' if r == 16 else ''}, compiled")
    for r in (0, 2):
        keep(f'w1abs_r{r}_compiled', abs_table(r, T.get(f'w1_r{r}_compiled')),
             f"W1 with ABS, run {r} ({'LP' if r == 2 else 'rule'}), compiled")
    # scaling: per-driver coefficients from W1; validation on the other sizes, by the formula
    # and by the component model with each size's own counts (load / market fits exclude it)
    val = []
    for r in (0, 2):
        w = T.get(f'w1_r{r}_compiled')
        if not w:
            continue
        coef = scaling(w)
        OUT.setdefault('scaling', {})[f'r{r}'] = coef
        for s in SIZES:
            pl = runs(f'sizes/{s}_cy_r{r}_plain_*.json')
            li = runs(f'sizes/{s}_cy_r{r}_lib_1.json')
            ce = runs(f'sizes/{s}_ex_r{r}_cells_1.json')
            if not pl or not li:
                continue
            SIZEFIT = size_fits(exclude=s)
            t = analyse(f'{s}_r{r}', pl, li, r, False, cells=ce[0] if ce else None, lp=(r == 2))
            SIZEFIT = size_fits()
            st = t['_st']
            f = apply_scaling(coef, st, li[0]['T'])
            mt = t['measured_total']['median']
            val.append(dict(size=s, run=r, T=li[0]['T'], opening_npkg=st['opening_npkg'],
                            measured=t['measured_total'], component_model_s=t['predicted_total_s'],
                            formula_s=f, drivers=drivers(st, li[0]['T']),
                            component_residual_pct=t['residual_pct'],
                            formula_residual_pct=100.0 * (mt - f) / mt))
            T[f'size_{s}_r{r}_compiled'] = t
    OUT['validation'] = val
    OUT['side'] = side()
    li = runs('full/w1_cy_r0_lib_1.json')
    if li:
        OUT['in_run_vs_hot_r0'] = in_run_vs_hot(li[0], 0)
    li = runs('full/w1_cy_r2_lib_1.json')
    if li:
        OUT['in_run_vs_hot_r2'] = in_run_vs_hot(li[0], 2)
    # seconds at stake: run 16 of the trial proxy (a Bermuda trial reads the run phase, not the
    # read-back), per trial and per nine-path best estimate (trials from results/context)
    bm = jload(RES / 'context' / 'bermuda_m1.json') if (RES / 'context' / 'bermuda_m1.json').exists() else None
    t16 = T.get('trial_r16_compiled')
    if t16 and bm:
        st = []
        for r in t16['rows']:
            if r['component'].startswith('Read-back'):
                continue
            st.append(dict(component=r['component'], per_trial_s=r['measured_s'],
                           per_best_estimate_cpu_s=r['measured_s'] * bm['rule']['trials'],
                           per_best_estimate_wall_s=r['measured_s'] * bm['rule']['trials'] / bm['workers']))
        OUT['stakes_trial'] = dict(trials=bm['rule']['trials'], workers=bm['workers'],
                                   run_phase_s=t16['phase_plain']['run'], rows=st)
    for t in T.values():
        t.pop('_st', None)
    OUT['tables'] = T
    dest = RES if MERGE == 'median' else RES / 'min_units'
    dest.mkdir(exist_ok=True)
    OUT['unit_costs_merged_by'] = MERGE
    json.dump(OUT, open(dest / 'attribution.json', 'w'), indent=1, default=float)
    with open(dest / 'tables.md', 'w') as f:
        f.write('\n'.join(md))
    for k, t in T.items():
        print(f"{k:28s} predicted {t['predicted_total_s']:7.2f}  measured {t['measured_total']['median']:7.2f}  "
              f"residual {t['residual_pct']:6.1f} %  flags {t['flags']}")
    for v in val:
        print(v['size'], v['run'], 'measured', round(v['measured']['median'], 2), 'components',
              round(v['component_model_s'], 2), 'formula', round(v['formula_s'], 2))


if __name__ == '__main__':
    main()
