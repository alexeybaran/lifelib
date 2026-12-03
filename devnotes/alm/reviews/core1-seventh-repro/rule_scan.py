"""Claim R: every rule decision of the fixture (paths 0, 1, 9003, 9004; every rule run), on the
code tree CORE (argv[1]) -> JSONL argv[2].  Per decision: re-decided (same plan?), swap trades
by (ccy, key, direction) [unwound / bought], independent post-trade liquidity vs floor + buffer
of the post-trade book (numpy), margin sales / excess / give-back, key-rate gap left beyond the
band, turnover, cash share; with argv[3] == 'instr' (f23970d only) the overlay is instrumented
(source patched in memory): passes of plan_swaps and whether they converged, strike rounds,
event order (bond purchases vs margin sales), give-back volume."""
import sys, json, inspect
CORE = sys.argv[1]
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from almcore.mandate import rules as RU
import almcore
print('almcore from', almcore.__file__, flush=True)
INSTR = len(sys.argv) > 3 and sys.argv[3] == 'instr'
LOG = []
if INSTR:
    src = inspect.getsource(RU)
    reps = [
        ("        for _ in range(passes):\n            moved = False",
         "        _np = 0\n        for _ in range(passes):\n            _np += 1\n            moved = False"),
        ("            if not moved:\n                break\n        out = []",
         "            if not moved:\n                break\n        _LOG.append(('plan_swaps', over_only, _np, moved, len(net)))\n        out = []"),
        ("            plan_all = plan_swaps(over_only)\n",
         "            plan_all = plan_swaps(over_only)\n            _LOG.append(('strike', over_only, len(plan_all)))\n"),
        ("            if B.bought > 0:\n                krs['margin_sales_after_purchases'] += 1\n",
         "            if B.bought > 0:\n                krs['margin_sales_after_purchases'] += 1\n            _LOG.append(('margin_sale', float(B.bought), float(short)))\n"),
        ("            B.unsell(idx, u)\n            margin_sold[idx] -= u",
         "            _LOG.append(('give_back', float(u @ h['proceeds'][idx]) * fx[rep], float(u @ h['cost_cash'][idx]), float(excess)))\n            B.unsell(idx, u)\n            margin_sold[idx] -= u"),
        ("        return short <= 0\n\n    def give_back",
         "        _LOG.append(('raise_end', float(short)))\n        return short <= 0\n\n    def give_back"),
    ]
    for a, b in reps:
        assert src.count(a) == 1, a
        src = src.replace(a, b)
    RU.__dict__['_LOG'] = LOG
    exec(compile(src, RU.__file__, 'exec'), RU.__dict__)
    ob = RU._Book.buy

    def buy(self, i, u):
        LOG.append(('buy', int(self.D.cand['kind'][i]), float(u * self.D.cand['price'][i] * self.D.fx[int(self.D.cand['ccy'][i])])))
        return ob(self, i, u)
    RU._Book.buy = buy
KEYS = RU.KEY_MONTHS
J = len(KEYS)
m = F.get()
specs = F.specs()
runs = [r for r, sp in sorted(specs.items()) if sp.strategy.kind == 'rule']
if len(sys.argv) > 4:
    runs = [int(x) for x in sys.argv[4].split(',')]
out = open(sys.argv[2], 'w')


def post_req(inp, pl):
    h, c = inp.held, inp.cand
    from almcore.portfoliolib import decision as dec
    q, cq = dec.post_units(inp, pl)
    S = c.dvd.shape[1] if c.n else (h.dvd.shape[1] if h is not None and h.n else 0)
    agg = []
    cdvd = dec.cand_dvd(inp)
    for k in range(S):
        if inp.buffer_mode == 'net':
            v = (float(q @ h.dvd[:, k]) if len(q) else 0.0) + float(cq @ cdvd[:, k])
        else:
            NS = int(max(np.max(h.netting, initial=-1) if len(q) else -1, np.max(c.netting, initial=-1))) + 1
            by = np.zeros(max(NS, 1))
            if len(q):
                ok = h.netting >= 0; by += np.bincount(h.netting[ok], q[ok] * h.dvd[ok, k], minlength=len(by))
            ok = c.netting >= 0; by += np.bincount(c.netting[ok], cq[ok] * cdvd[ok, k], minlength=len(by))
            v = float(np.minimum(by, 0).sum())
        agg.append(v)
    worst = min(agg) if agg else 0.0
    if inp.cap_gains:
        worst = min(worst, 0.0)
    if inp.window is None:
        buf = max(0.0, -worst) if S else float(inp.buffer)
    else:
        cf = float(inp.window) + (float(q @ h.wcf) if len(q) else 0.0) + float(cq @ c.wcf)
        buf = max(0.0, -(cf + worst))
    liq = dec.liquidity(inp, np.asarray(inp.cash, float) + np.asarray(pl.cash_delta, float))
    return float(inp.floor), buf, liq


for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
    for r in runs:
        R = m.Path[s].Run[r]
        fxv = m.Path[s].fxv
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            pl = R.decision(t)['plan']
            if pl.method != 'rule':
                continue
            inp = R.Decision[t].inputs()
            LOG.clear()
            pl2 = R.strategy().decide(inp)
            same = all(np.array_equal(np.asarray(getattr(pl, f)), np.asarray(getattr(pl2, f)))
                       for f in ('buy_rows', 'buy_units', 'sell_units', 'cash_delta'))
            h, c = inp.held, inp.cand
            unw, buys = {}, {}
            if h is not None and h.n:
                key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
                for a, b, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
                    i = key[(int(a), int(b))]
                    if h.deriv[i] and h.kind[i] == 1 and u > 1e-9:
                        j = int(np.argmin(np.abs(KEYS - max(h.last[i] - t, 0)))); col = int(h.ccy[i]) * J + j
                        d = int(np.sign(h.q[i] * h.kr[i, col]))
                        unw[f'{col}:{d}'] = unw.get(f'{col}:{d}', 0.0) + abs(u) * h.notional[i]
            for row, u in zip(pl.buy_rows, pl.buy_units):
                ci = int(np.searchsorted(c.row, row))
                if c.deriv[ci] and c.kind[ci] == 1 and u > 1e-9:
                    j = int(np.argmin(np.abs(KEYS - c.tenor[ci]))); col = int(c.ccy[ci]) * J + j
                    d = int(np.sign(u * c.kr[ci, col]))
                    buys[f'{col}:{d}'] = buys.get(f'{col}:{d}', 0.0) + abs(u) * c.notional[ci]
            flags = []
            for k_, v in buys.items():
                col, d = k_.split(':')
                if f'{col}:{-int(d)}' in buys:
                    flags.append(('two directions', k_))
                if k_ in unw:
                    flags.append(('unwind+restrike', k_, unw[k_], v))
            fl, buf, liq = post_req(inp, pl)
            d_ = pl.diagnostics
            tv, k = d_['turnover'], d_.get('kr_rebalance', {})
            gl = k.get('gap_left', {})
            rec = dict(s=s, r=r, t=t, same=same, mode=k.get('mode'), unw=unw, buys=buys, flags=flags,
                       floor=fl, buf=buf, liq=liq, excess=liq - fl - buf,
                       floor_gap=float(d_.get('floor_gap', 0.0)),
                       sales=tv['sales'], purchases=tv['purchases'], turnover_share=tv['turnover_share'],
                       base=tv['base'], forced=tv['forced_sales'],
                       bidoffer=tv['bidoffer_bonds'] + tv['bidoffer_derivs'], bo_d=tv['bidoffer_derivs'],
                       margin_sales=k.get('margin_sales', 0.0), margin_excess=k.get('margin_excess'),
                       msap=k.get('margin_sales_after_purchases'),
                       swap_notional=k.get('swap_notional', 0.0), swap_unwound=k.get('swap_unwound', 0.0),
                       kr_bond_sales=k.get('bond_sales', 0.0), by_key=k.get('by_key', {}),
                       gap_left=gl, gap_left_total=float(sum(gl.values())),
                       cash_value=float(R.cash(t) @ fxv(t)) / float(R.value(t)),
                       plan_digest=__import__('almcore.mandate.xmandate', fromlist=['x']).plan_digest(pl))
            if INSTR:
                rec['log'] = [list(x) for x in LOG]
            out.write(json.dumps(rec, default=float) + '\n'); out.flush()
            print(s, r, t, 'same' if same else 'DIFF', flags[:2], f"ex {rec['excess']:,.1f} ms {rec['margin_sales']:,.0f}", flush=True)
# per-run month cash shares
cs = {}
for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
    for r in runs:
        R = m.Path[s].Run[r]; fxv = m.Path[s].fxv
        cs[f'{s}:{r}'] = [float(R.cash(t) @ fxv(t)) / float(R.value(t)) for t in range(R.v0(), R.last() + 1)]
out.write(json.dumps(dict(cash_share=cs)) + '\n')
