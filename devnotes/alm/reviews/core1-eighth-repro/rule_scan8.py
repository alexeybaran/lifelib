"""Eighth check, claim M1 / m3: every rule decision of the fixture (paths 0, 1, 9003, 9004; every
rule run) on the 62db253 tree -> JSONL argv[1].  Per decision (same fields as rev7's rule_scan.py
so it compares with rule_before.jsonl (a50f502) and rule_after.jsonl (f23970d)) plus:
  gap_cause, purchases_held_back, bond_purchases_kept, ladder_short (the rule's own);
  instrumentation (source patched in memory; the logic unchanged): hold_back rounds (short,
  bought entries, exit reason: fits / nothing bought / 8 rounds exhausted), every bond purchase
  (stage 'key' or 'rest', key column) and every hold-back unbuy (which purchase, units, value);
  INDEPENDENT cause check at the end of the decision for every key with a gap left: the par swap
  the overlay would strike there, the units that would close the gap to the band, and the caps of
  the ladder (on the final book), of the notional limit (recomputed from the final book) and of
  the margin room (B.margin.cap); held swaps that could be unwound against the gap (units x risk)
  and their ladder effect; the binding constraint by this measure;
  ladder shortfall recomputed independently (cash + receipts - need, worst bucket, reporting)."""
import sys, json, inspect
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
from almcore.mandate import rules as RU
import almcore
print('almcore from', almcore.__file__, flush=True)
LOG = []
FIN = {}
src = inspect.getsource(RU)
reps = [
    # hold_back rounds
    ("        for _ in range(8):                    # converges geometrically (~20x a round)\n"
     "            short, _ = plan_margin(plan_swaps(False))\n"
     "            if short <= 0 or not bought:\n"
     "                return\n",
     "        for _k in range(8):                    # converges geometrically (~20x a round)\n"
     "            short, _ = plan_margin(plan_swaps(False))\n"
     "            _LOG.append(('hb_round', _k, float(short), len(bought), float(room())))\n"
     "            if short <= 0 or not bought:\n"
     "                _LOG.append(('hb_exit', 'fits' if short <= 0 else 'nothing bought', _k))\n"
     "                return\n"),
    ("            while bought and bought[-1][1] <= 1e-12:\n                bought.pop()\n",
     "            while bought and bought[-1][1] <= 1e-12:\n                bought.pop()\n"
     "        _LOG.append(('hb_exit', '8 rounds', 8, float(plan_margin(plan_swaps(False))[0])))\n"),
    ("                x = min(u, want / max(per, 1e-12))\n                B.unbuy(i, x)\n",
     "                x = min(u, want / max(per, 1e-12))\n"
     "                _LOG.append(('unbuy', int(i), float(x), float(x * per), float(u), int(c['ccy'][i]), float(D.cands.book.u_tenor[c['row'][i]])))\n"
     "                B.unbuy(i, x)\n"),
    # bond purchases
    ("                    B.buy(i, u)\n                    bought.append([int(i), float(u)])\n",
     "                    B.buy(i, u)\n                    bought.append([int(i), float(u)])\n"
     "                    _LOG.append(('buy_bond', 'key', int(i), float(u), float(u * c['price'][i] * fx[cc]), int(col)))\n"),
    ("                B.buy(i, u)\n                bought.append([int(i), float(u)])\n                n_left = max(n_left - 1, 1)\n    trace.append",
     "                B.buy(i, u)\n                bought.append([int(i), float(u)])\n"
     "                _LOG.append(('buy_bond', 'rest', int(i), float(u), float(u * c['price'][i] * fx[cc]), -1))\n"
     "                n_left = max(n_left - 1, 1)\n    trace.append"),
    ("                        plan_why[col] = 'ladder'\n                        continue\n",
     "                        plan_why[col] = 'ladder'\n                        _CUT.add(col)\n                        continue\n"),
    ("        plan_why.clear()\n", "        plan_why.clear()\n        _CUT.clear()\n"),
    ("    B.kr_rebalance = krs\n    B.trace = trace\n",
     "    _fin_check()\n    B.kr_rebalance = krs\n    B.trace = trace\n"),
]
fin_fn = '''
    def _fin_check():
        out = {}
        rm = room()
        nleft = p.deriv_notional_max * base - float(h['absq'] @ h['notional']) \\
            - sum(abs(u) * c['notional'][i] for i, u in B.buys.items()) + float(B.sold @ h['notional'])
        sw_ = np.nonzero((c['kind'] == 1) & live)[0]
        g_all = D.L_kr - B.kr
        for cc in range(C):
            for j in range(J):
                col = cc * J + j
                g = g_all[col]
                if abs(g) - band[col] <= 1e-9:
                    continue
                cand = sw_[(c['ccy'][sw_] == cc) & (np.abs(tenor_c[sw_] - KEY_MONTHS[j]) <= 6)]
                cand = cand[np.sign(c['kr'][cand, col]) == np.sign(g)]
                rec = dict(gap=float(g), beyond=float(abs(g) - band[col]), band=float(band[col]))
                if len(cand):
                    i = int(cand[np.lexsort((c['hash'][cand], c['netting'][cand]))[0]])
                    need_u = (abs(g) - 0.5 * band[col]) / abs(c['kr'][i, col])
                    rec.update(swap=i, need_units=float(need_u),
                               lad_cap=float(lad_cap(c['lad'][i], B.cash, B.lad)),
                               not_cap=float(max(nleft, 0.0) / max(c['notional'][i], 1e-12)),
                               margin_cap=float(B.margin.cap(c, i, rm, c['cost'][i])))
                else:
                    rec.update(swap=None)
                # held swaps whose unwind would move the gap the right way
                unw = []
                for k in held_irs:
                    if int(h['ccy'][k]) != cc or int(near_h[k]) != j:
                        continue                 # the rule unwinds only held swaps nearest the key
                    ek = -h['sgn'][k] * h['kr'][k, col]
                    fr = h['free'][k] - B.sold[k]
                    if np.sign(ek) == np.sign(g) and ek != 0 and fr > 1e-12:
                        li = -h['sgn'][k] * h['lad'][k]
                        li = li + np.repeat(np.arange(C) == int(h['ccy'][k]), nb) * h['proceeds'][k]   # its cash too
                        unw.append((int(k), float(fr * abs(ek)), float(lad_cap(li, B.cash, B.lad) * abs(ek)),
                                    float(np.min(li)) if len(li) else 0.0))
                rec['unwind_capacity'] = float(sum(x[1] for x in unw))
                rec['unwind_capacity_ladder_ok'] = float(sum(min(x[1], x[2]) for x in unw))
                out[f'{cc}:{int(KEY_MONTHS[j])}'] = rec
        lr = (np.repeat(B.cash, nb) + B.lad - need.ravel()).reshape(C, nb)
        _FIN.clear()
        _FIN.update(keys=out, room=float(rm), notional_left=float(nleft),
                    ladder_short_indep=float(np.maximum(-lr.min(1), 0.0) @ fx),
                    margin_head=float(rm - B.margin.buffer()),
                    bought_left=[[int(i), float(u)] for i, u in bought],
                    cut_cols=sorted(int(x) for x in _CUT), why=dict((int(a), b_) for a, b_ in plan_why.items()))
'''
for a, b in reps:
    assert src.count(a) == 1, a
    src = src.replace(a, b)
anchor = "    # ------------------------------------------------------------------ 5. FX hedge, swaps\n"
assert src.count(anchor) == 1
src = src.replace(anchor, fin_fn + anchor)
RU.__dict__['_LOG'] = LOG
RU.__dict__['_FIN'] = FIN
RU.__dict__['_CUT'] = set()
exec(compile(src, RU.__file__, 'exec'), RU.__dict__)

import model_fixture as F
KEYS = RU.KEY_MONTHS
J = len(KEYS)
m = F.get()
specs = F.specs()
runs = [r for r, sp in sorted(specs.items()) if sp.strategy.kind == 'rule']
if len(sys.argv) > 2:
    runs = [int(x) for x in sys.argv[2].split(',')]
out = open(sys.argv[1], 'w')
sys.path.insert(0, '/home/user/alm_build/rev7-scratch')


def post_req(inp, pl):
    from almcore.portfoliolib import decision as dec
    h, c = inp.held, inp.cand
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
            # bond bid-offer of the plan, independently: net units x cost
            bo_b = 0.0
            for row, u in zip(pl.buy_rows, pl.buy_units):
                ci = int(np.searchsorted(c.row, row))
                if not c.deriv[ci]:
                    bo_b += abs(u) * float(c.cost_cash[ci]) if hasattr(c, 'cost_cash') else 0.0
            # units of each bond bought in the plan vs bought / unbought in the log
            buy_by_row = {}
            for row, u in zip(pl.buy_rows, pl.buy_units):
                buy_by_row[int(row)] = buy_by_row.get(int(row), 0.0) + float(u)
            fl, buf, liq = post_req(inp, pl)
            d_ = pl.diagnostics
            tv, k = d_['turnover'], d_.get('kr_rebalance', {})
            gl = k.get('gap_left', {})
            rec = dict(s=s, r=r, t=t, same=same, mode=k.get('mode'),
                       floor=fl, buf=buf, liq=liq, excess=liq - fl - buf,
                       sales=tv['sales'], purchases=tv['purchases'], turnover_share=tv['turnover_share'],
                       base=tv['base'], forced=tv['forced_sales'],
                       bidoffer=tv['bidoffer_bonds'] + tv['bidoffer_derivs'], bo_d=tv['bidoffer_derivs'],
                       bo_b=tv['bidoffer_bonds'], bo_b_indep=bo_b,
                       margin_sales=k.get('margin_sales', 0.0), margin_excess=k.get('margin_excess'),
                       swap_notional=k.get('swap_notional', 0.0), swap_unwound=k.get('swap_unwound', 0.0),
                       kr_bond_sales=k.get('bond_sales', 0.0), by_key=k.get('by_key', {}),
                       gap_left=gl, gap_left_total=float(sum(gl.values())),
                       gap_cause=k.get('gap_cause', {}), purchases_held_back=k.get('purchases_held_back', 0.0),
                       bond_purchases_kept=k.get('bond_purchases_kept', 0.0),
                       ladder_short=k.get('ladder_short', 0.0),
                       fin=dict(FIN), log=[list(x) for x in LOG],
                       cand_rows={int(i): int(c.row[i]) for i in {x[2] for x in LOG if x[0] == 'buy_bond'} | {x[1] for x in LOG if x[0] == 'unbuy'}},
                       buy_by_row=buy_by_row,
                       cash_value=float(R.cash(t) @ m.Path[s].fxv(t)) / float(R.value(t)),
                       plan_digest=__import__('almcore.mandate.xmandate', fromlist=['x']).plan_digest(pl))
            out.write(json.dumps(rec, default=float) + '\n'); out.flush()
            nhb = sum(1 for x in LOG if x[0] == 'hb_round')
            print(s, r, t, 'same' if same else 'DIFF', f"gap {rec['gap_left_total']:,.0f} hb {rec['purchases_held_back']:,.0f} rounds {nhb}",
                  [x for x in LOG if x[0] == 'hb_exit'], flush=True)
cs = {}
for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
    for r in runs:
        R = m.Path[s].Run[r]; fxv = m.Path[s].fxv
        cs[f'{s}:{r}'] = [float(R.cash(t) @ fxv(t)) / float(R.value(t)) for t in range(R.v0(), R.last() + 1)]
out.write(json.dumps(dict(cash_share=cs)) + '\n')
