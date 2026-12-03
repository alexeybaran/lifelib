"""Build (export, pure Python, no compile) a small fixture-like model with the reviewer's
strategies and check each run: evaluation, identities, replay, limits, floor gap, plans.
argv: folder [build|check|live]  -> JSON lines on stdout."""
import sys, json, math, traceback, time
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE + '/tests'); sys.path.insert(0, CORE)
sys.path.insert(0, '/home/user/alm_build/rev9-scratch/strats')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
import example_strategy
import my_strategies as MS
from almcore.portfoliolib import RunSpec, StrategySpec, Position
from model import build, export, universe as U

T = F.T
folder = sys.argv[1]
mode = sys.argv[2] if len(sys.argv) > 2 else 'check'
ob, w, enc = F.position()
ENC = Position(books=((0, ob), (-2, 'supplier')), units=(w, np.array([1.0e5, 4.0e4])),
               encumbered=(enc, np.zeros(2)), cash=(('USD', 1.0e5), ('EUR', 2.0e4)))
SP = {
    68: RunSpec(horizon=T, strategy=StrategySpec('equal_weight'), label='example'),
    100: RunSpec(horizon=T, strategy=StrategySpec('barbell'), label='barbell'),
    101: RunSpec(horizon=T, strategy=StrategySpec('barbell_swap'), label='barbell + swaps 50%'),
    102: RunSpec(horizon=T, strategy=StrategySpec('barbell_swap', (('hedge_share', 1.0),)), label='barbell + swaps 100%'),
    103: RunSpec(horizon=T, strategy=StrategySpec('stateful'), label='stateful'),
    104: RunSpec(horizon=T, decision_every=6, strategy=StrategySpec('barbell_swap'), label='barbell + swaps, 6-monthly'),
    105: RunSpec(horizon=T, strategy=StrategySpec('barbell', (('between', 'reinvest'),)), label='barbell + reinvest (hybrid)'),
    110: RunSpec(horizon=T, strategy=StrategySpec('bad_oversell'), label='oversell'),
    111: RunSpec(horizon=T, opening=ENC, strategy=StrategySpec('bad_encumbered'), label='sell encumbered'),
    112: RunSpec(horizon=T, strategy=StrategySpec('bad_overbuy'), label='overbuy'),
    113: RunSpec(horizon=T, strategy=StrategySpec('bad_limit'), label='limit'),
    114: RunSpec(horizon=T, strategy=StrategySpec('bad_nan'), label='nan via plan_from_units'),
    115: RunSpec(horizon=T, strategy=StrategySpec('bad_nan_raw'), label='nan raw'),
    116: RunSpec(horizon=T, strategy=StrategySpec('bad_nocost'), label='cost 0'),
    117: RunSpec(horizon=T, strategy=StrategySpec('bad_nocost', (('cost_factor', -5.0),)), label='cost negative'),
    118: RunSpec(horizon=T, strategy=StrategySpec('bad_unsorted'), label='unsorted buy rows'),
    119: RunSpec(horizon=T, opening=ENC, strategy=StrategySpec('barbell'), label='barbell, encumbered opening'),
}
STRATS = {**example_strategy.STRATEGIES, **MS.STRATEGIES}
KW = dict(specs=SP, views_=F.views_(), templates=U.template_books(T, every=6), closes=range(-1, T, 6),
          supplier=dict(offer_months=(11, 23), cpr_beta=4.0), flow_candidates=True, strategies=STRATS)
PKG = 'rev9_strat_model'

if mode == 'build':
    t0 = time.time()
    export.export(folder, T, package=PKG, **KW)
    print('exported', time.time() - t0)
    sys.exit(0)
if mode == 'live':
    m = build.build_model(horizon=T, **KW)
else:
    m = export.load(folder, PKG)

from model import replay


def check(s, r):
    R = m.Path[s].Run[r]
    rec = dict(s=s, r=r, label=SP[r].label)
    try:
        for t in range(R.v0(), R.last() + 1):
            R.cash(t)
    except Exception as e:
        rec['eval_error'] = f'{type(e).__name__}: {str(e)[:300]}'
        rec['tb'] = traceback.format_exc()[-1200:]
        return rec
    try:
        rs = [R.month_row(t) for t in range(R.v0(), R.last() + 1)]
        bal = max(abs(x['value']) for x in rs if not math.isnan(x['value']))
        rec['id_cash'] = max(max(abs(v) for v in x['id_cash']) for x in rs) / bal
        vals = [abs(x['id_value']) for x in rs if not math.isnan(x['id_value'])]
        rec['id_value'] = max(vals) / bal if vals else None
        rec['id_value_nan'] = sum(math.isnan(x['id_value']) for x in rs)
        rec['id_units'] = max(x['id_units'] for x in rs)
        rec['id_opening'] = abs(R.id_opening()) / bal
        rec['value_end'] = float(R.value(R.last()))
        rec['cash_min_rep'] = min(float(np.asarray(R.cash(t)) @ m.Path[s].fxv(t)) for t in range(R.v0(), R.last() + 1))
    except Exception as e:
        rec['id_error'] = f'{type(e).__name__}: {str(e)[:300]}'
    try:
        out = replay.replay(replay.trade_log(R))
        rec['replay'] = {k: out[k] for k in ('months_checked', 'monthly_cash_rel', 'monthly_units_abs',
                                              'monthly_coll_rel', 'open_rel', 'short_min', 'oversold_max')}
    except Exception as e:
        rec['replay_error'] = f'{type(e).__name__}: {str(e)[:300]}'
    dec = []
    for t in range(R.v0(), R.last() + 1):
        if not R.is_decision(t):
            continue
        try:
            pl = R.decision(t)['plan']
            d = pl.diagnostics
            ent = dict(t=t, method=pl.method, nbuy=len(pl.buy_rows), nsell=len(pl.sell_units),
                       buy_val=float(np.sum(pl.buy_units * pl.buy_price)),
                       sell_val=float(np.sum(pl.sell_units * pl.sell_price)),
                       cost=[float(x) for x in pl.cost], floor_gap_plan=d.get('floor_gap'),
                       floor_gap_model=float(R.floor_gap(t)), method_month=R.plan(t).method)
            try:
                ent['breaches'] = str(R.limit_breaches(t))[:300]
            except Exception as e:
                ent['breaches'] = f'error {type(e).__name__}: {e}'[:200]
            if 'swap_info' in d:
                ent['swap_info'] = d['swap_info']
            if 'seen' in d:
                ent['seen'] = d['seen']; ent['obj'] = d['obj']
            nd = [i for i, r_ in enumerate(pl.buy_rows) if R.Decision[t].inputs().cand.deriv[np.searchsorted(R.Decision[t].inputs().cand.row, r_)]]
            ent['n_deriv_bought'] = len(nd)
            dec.append(ent)
        except Exception as e:
            dec.append(dict(t=t, error=f'{type(e).__name__}: {str(e)[:200]}'))
    rec['decisions'] = dec
    return rec


runs = [int(x) for x in sys.argv[3].split(',')] if len(sys.argv) > 3 else sorted(SP)
paths = [int(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else [0, 1, F.STRESS_DEC_ID]
for s in paths:
    for r in runs:
        print(json.dumps(check(s, r), default=str), flush=True)
