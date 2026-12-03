"""kr_rebalance='bonds' (fixture run 13, haircuts): per decision, the plan and the rule's key-rate
diagnostics on the tree CORE (argv[1]) with the f23970d overlay partly reverted in memory
(argv[3], comma list): 'keyorder' (the netted plan executed in the order it was planned -- keys from the longest -- instead of by candidate index), 'finalraise' (the final overlay may raise margin after the purchases, as a50f502 did), 'oldroom' (a50f502's room(): reporting cash alone, foreign cash at its
ladder need, 0 when the reporting currency is below its ladder), 'pass1' (plan_swaps a single
pass), 'none'.  -> JSONL argv[2]."""
import sys, json, inspect
CORE = sys.argv[1]
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from almcore.mandate import rules as RU, xmandate
variants = sys.argv[3].split(',') if len(sys.argv) > 3 else ['none']
runs = [int(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else [13]
src = inspect.getsource(RU)
if 'oldroom' in variants:
    a = ("        short = float(np.maximum(t0 - B.cash, 0.0) @ fx)       # ladders the cash does not meet\n"
         "        return max(float(B.cash @ fx) - floor * 1.0001 - short, 0.0) / 1.0001\n")
    b = ("        if B.cash[rep] < t0[rep]:\n            return 0.0\n"
         "        others = float(np.delete(t0 * fx, rep).sum()) if C > 1 else 0.0\n"
         "        return max(B.cash[rep] * fx[rep] + others - floor * 1.0001, 0.0) / 1.0001\n")
    assert src.count(a) == 1
    src = src.replace(a, b)
if 'pass1' in variants:
    a = "    def plan_swaps(over_only, passes=6):"
    assert src.count(a) == 1
    src = src.replace(a, "    def plan_swaps(over_only, passes=1):")
if 'keyorder' in variants:
    a = "        for (base_, i), v in sorted(net.items(), key=lambda kv: (kv[0][0] == 'buy', kv[0][1])):"
    assert src.count(a) == 1
    src = src.replace(a, "        for (base_, i), v in net.items():                 # first-planned order (keys from the longest)")
if 'finalraise' in variants:
    a = "        execute(plan_swaps(False))              # within the room: no sale after a purchase\n"
    assert src.count(a) == 1
    src = src.replace(a, "        _pl = plan_swaps(False)\n        if rebalance and not kr_by_bonds:\n            raise_margin(_pl)\n        execute(_pl)\n")
if src != inspect.getsource(RU):
    exec(compile(src, RU.__file__, 'exec'), RU.__dict__)
m = F.get()
out = open(sys.argv[2], 'w')
for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
    for r in runs:
        R = m.Path[s].Run[r]
        tot = dict(turnover=0.0, kr_bond=0.0, swap_notional=0.0, bidoffer=0.0, sales=0.0, purchases=0.0)
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            pl = R.decision(t)['plan']
            d = pl.diagnostics
            tv, k = d['turnover'], d.get('kr_rebalance', {})
            rec = dict(s=s, r=r, t=t, variant=sys.argv[3] if len(sys.argv) > 3 else 'none',
                       digest=xmandate.plan_digest(pl), sales=tv['sales'], purchases=tv['purchases'],
                       turnover_share=tv['turnover_share'], base=tv['base'],
                       bidoffer=tv['bidoffer_bonds'] + tv['bidoffer_derivs'],
                       kr_bond_sales=k.get('bond_sales', 0.0), by_key=k.get('by_key', {}),
                       swap_notional=k.get('swap_notional', 0.0), swap_bidoffer=k.get('swap_bidoffer', 0.0),
                       margin_sales=k.get('margin_sales', 0.0), gap_left=k.get('gap_left', {}),
                       mode=k.get('mode'))
            for a_, b_ in (('turnover', 'turnover_share'), ('kr_bond', 'kr_bond_sales'),
                           ('swap_notional', 'swap_notional'), ('bidoffer', 'bidoffer'),
                           ('sales', 'sales'), ('purchases', 'purchases')):
                tot[a_] += rec[b_]
            out.write(json.dumps(rec, default=float) + '\n')
        out.write(json.dumps(dict(total=1, s=s, r=r, variant=sys.argv[3] if len(sys.argv) > 3 else 'none', **tot)) + '\n')
        out.flush()
        print(s, r, {k_: round(v, 4) for k_, v in tot.items()}, flush=True)
