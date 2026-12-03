"""F1b: per rule decision (swaps mode), the swap trades by (ccy, key, direction): unwinds of held
swaps, purchases; flags opposite purchases at one key in one decision, unwind + re-strike of the
same direction at one key, unwinds of packages; offsetting notional at a key post-trade."""
import sys, json
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
from almcore.mandate import rules as RU
KEYS = RU.KEY_MONTHS
paths = [int(x) for x in sys.argv[1].split(',')]
runs = [int(x) for x in sys.argv[2].split(',')]
out = open(sys.argv[3], 'w')
J = len(KEYS)
for s in paths:
    for r in runs:
        R = m.Path[s].Run[r]
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            inp = R.Decision[t].inputs(); pl = R.decision(t)['plan']
            if pl.method != 'rule':
                continue
            h, c = inp.held, inp.cand
            unw, buys, flags = {}, {}, []
            pos = {}
            def add(d, k, v): d[k] = d.get(k, 0.0) + v
            q = np.asarray(h.q, float).copy() if h is not None and h.n else np.zeros(0)
            if h is not None and h.n:
                key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
                near = np.argmin(np.abs(np.maximum(h.last - t, 0)[:, None] - KEYS[None, :]), 1)
                for a, b, d in zip(pl.sell_cohort, pl.sell_row, pl.sell_dq):
                    i = key[(int(a), int(b))]
                    q[i] += d
                    if h.deriv[i]:
                        j = int(near[i]); col = int(h.ccy[i]) * J + j
                        dirn = int(np.sign(np.sign(h.q[i]) * h.kr[i, col]))   # + payer-like, - receiver-like
                        add(unw, (int(h.ccy[i]), j, dirn), abs(d) * h.notional[i])
                        if h.kind[i] != 1:
                            flags.append(('unwound non-IRS deriv', int(i), int(h.kind[i])))
                    elif h.kind[i] == 0 and np.any(h.krd[i] != 0) if hasattr(h, 'krd') else False:
                        pass
                for i in np.nonzero(h.deriv & (h.kind == 1))[0]:
                    j = int(near[i]); col = int(h.ccy[i]) * J + j
                    dirn = int(np.sign(np.sign(h.q[i]) * h.kr[i, col]))
                    add(pos, (int(h.ccy[i]), j), np.sign(dirn) * abs(q[i]) * h.notional[i])
                    add(pos, ('g', int(h.ccy[i]), j), abs(q[i]) * h.notional[i])
            for row, u in zip(pl.buy_rows, pl.buy_units):
                ci = int(np.searchsorted(c.row, row))
                if not (c.deriv[ci] and c.kind[ci] == 1):
                    continue
                j = int(np.argmin(np.abs(KEYS - c.tenor[ci]))); col = int(c.ccy[ci]) * J + j
                dirn = int(np.sign(np.sign(u) * c.kr[ci, col]))
                add(buys, (int(c.ccy[ci]), j, dirn), abs(u) * c.notional[ci])
                add(pos, (int(c.ccy[ci]), j), dirn * abs(u) * c.notional[ci])
                add(pos, ('g', int(c.ccy[ci]), j), abs(u) * c.notional[ci])
            for (cc, j, d), v in buys.items():
                if (cc, j, -d) in buys:
                    flags.append(('opposite buys at one key', cc, int(KEYS[j]), d, round(v), round(buys[(cc, j, -d)])))
                if (cc, j, d) in unw:
                    flags.append(('unwind + re-strike same direction', cc, int(KEYS[j]), d, round(unw[(cc, j, d)]), round(v)))
            gross = sum(v for k, v in pos.items() if k[0] == 'g')
            netk = sum(abs(v) for k, v in pos.items() if k[0] != 'g')
            rec = dict(s=s, r=r, t=t, unwound=sum(unw.values()), bought=sum(buys.values()), gross=gross,
                       net_by_key=netk, offset=gross - netk, flags=flags,
                       kr_unwound=pl.diagnostics.get('kr_rebalance', {}).get('swap_unwound', 0.0))
            out.write(json.dumps(rec, default=float) + '\n'); out.flush()
            print(s, r, t, f"unw {rec['unwound']:,.0f} (diag {rec['kr_unwound']:,.0f}) bought {rec['bought']:,.0f} gross {gross:,.0f} offset {gross-netk:,.0f}", flags, flush=True)
