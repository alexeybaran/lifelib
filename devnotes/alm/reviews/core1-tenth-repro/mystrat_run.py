"""Run the reviewer's own strategy live (small fixture, T=24 like tests/test_live.py) and check
identities, replay, floor gap, plan checks; then strategy_env on it (m4)."""
import sys, json, math, time, subprocess
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE + '/tests'); sys.path.insert(0, CORE)
sys.path.insert(0, '/home/user/alm_build/rev10-scratch/mystrat')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F  # noqa
from almcore.portfoliolib import RunSpec, StrategySpec
from model import build, universe as U, replay
from rev10strats import sellbuy

T = 24
t0 = time.time()
specs = {0: RunSpec(horizon=T, strategy=StrategySpec('sell_long_buy_short_gov'), label='mine'),
         1: RunSpec(horizon=T, strategy=StrategySpec('sell_long_buy_short_gov', (('between', 'reinvest'), ('sell_share', 0.3))),
                    label='mine + reinvest'),
         2: RunSpec(horizon=T, label='rule')}
m = build.build_model(model_name='REV10mine', horizon=T, specs=specs,
                      templates=U.template_books(T, n_issuers=2), strategies=sellbuy.STRATEGIES)
print('built', round(time.time() - t0, 1), flush=True)
for s in (0, 9001):
    for r in (0, 1, 2):
        R = m.Path[s].Run[r]
        rec = dict(s=s, r=r)
        try:
            rs = [R.month_row(t) for t in range(R.v0(), R.last() + 1)]
            bal = max(abs(x['value']) for x in rs)
            rec.update(value_end=rs[-1]['value'], id_cash=max(max(abs(v) for v in x['id_cash']) for x in rs) / bal,
                       id_value=max(abs(x['id_value']) for x in rs if not math.isnan(x['id_value'])) / bal,
                       shortfall=max(x['shortfall'] for x in rs))
            dec = []
            for t in range(R.v0(), R.last() + 1):
                if R.is_decision(t):
                    pl = R.decision(t)['plan']
                    inp = R.Decision[t].inputs()
                    dec.append(dict(t=t, method=R.plan(t).method, nbuy=len(pl.buy_rows), nsell=len(pl.sell_units),
                                    buy_val=float(np.sum(pl.buy_units * pl.buy_price)),
                                    sell_val=float(np.sum(pl.sell_units * pl.sell_price)),
                                    floor_gap=R.floor_gap(t), plan_floor_gap=pl.diagnostics.get('floor_gap'),
                                    liq_after_minus_req=R.liquidity_after_decision(t) - R.cash_floor(t) - R.buffer_after(t),
                                    cost_supplied='cost_supplied' in pl.diagnostics))
            rec['decisions'] = dec
            rp = replay.replay(replay.trade_log(R))
            rec['replay'] = {k: rp[k] for k in ('monthly_cash_rel', 'monthly_units_abs', 'short_min', 'oversold_max')}
        except Exception as e:
            import traceback
            rec['error'] = f'{type(e).__name__}: {e}'[:400]
            rec['tb'] = traceback.format_exc()[-800:]
        print(json.dumps(rec, default=float), flush=True)
m.close()
# m4: the compiler's environment for a strategy in a package
from model import compile as cmp
env = cmp.strategy_env(sellbuy.STRATEGIES)
print('PYTHONPATH[0]', env['PYTHONPATH'].split(':')[0])
out = subprocess.run([sys.executable, '-c', 'import pickle, rev10strats.sellbuy as s; print(pickle.loads(pickle.dumps(s.SellLongBuyShortGov)).kind)'],
                     env=env, capture_output=True, text=True, cwd='/')
print('subprocess import:', out.returncode, out.stdout.strip(), out.stderr.strip()[-300:])
print('total', round(time.time() - t0, 1))
