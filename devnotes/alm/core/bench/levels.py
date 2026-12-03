"""Bid-offer levels by instrument family, printed from the data (fourth review m4): over the
fixture's decisions (months 11 and 23, paths 0 / 1 / 9003, every run), the candidates and the
holdings with flows left -- each family's cash part half-spread on price (bp; cost_cash /
|cash value|) and its derivative part's cost per notional (bp; cost_deriv / notional), as
min-max ranges.  usage: python bench/levels.py  (exports the T = 36 fixture if needed)"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / 'tests')]
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402
import model_fixture as F  # noqa: E402


def collect(m, paths=(0, 1, F.STRESS_DEC_ID), months=(11, 23)):
    out = {}
    for s in paths:
        P = m.Path[s]
        for r in sorted(F.specs()):
            R = P.Run[r]
            for t in months:
                if not R.is_decision(t):
                    continue
                D = R.Decision[t]
                inp = D.inputs()
                pool = D.pool()
                date = int(R.ctx(t).date)
                tabs = [('candidate', inp.cand, lambda i, x=inp.cand: (pool, int(x.row[i])))]
                if inp.held is not None and inp.held.n:
                    tabs.append(('held', inp.held, lambda i, x=inp.held: (
                        R.cohort(int(x.cohort[i])), int(x.row[i]))))
                for side, x, where in tabs:
                    for i in range(x.n):
                        b, w = where(i)
                        if getattr(b, 'kind', 'legs') != 'legs' or w >= b.npkg:
                            continue
                        bk = getattr(b, 'book', b)
                        legs = bk.pk_leg[bk.pk_lo[w]:bk.pk_lo[w + 1]]
                        live_d = any(bool(bk.lg_deriv[l]) and
                                     bk.a['cf_date'][bk.a['cf_lo'][l]:bk.a['cf_lo'][l + 1]].max() > date
                                     for l in legs)
                        fam = str(bk.pk_family[w]) if hasattr(bk, 'pk_family') else str(b.pk_family[w])
                        if fam in ('BOND', 'FRN'):
                            con = b.contracts[w] if w < len(b.contracts) else {}
                            fam = f"{fam} {con.get('rating')} {'EUR' if int(x.ccy[i]) else 'USD'}"
                        e = out.setdefault(fam, dict(cash=[], deriv=[], n=0))
                        e['n'] += 1
                        vc = abs(float(x.vcash[i]) * float(inp.fx[int(x.ccy[i])]))
                        if vc > 0 and x.cost_cash[i] > 0:
                            e['cash'].append(1e4 * float(x.cost_cash[i]) / vc)
                        if live_d and x.notional[i] > 0:
                            e['deriv'].append(1e4 * float(x.cost_deriv[i]) / float(x.notional[i]))
    return out


def rng(v):
    if not v:
        return '--'
    lo, hi = min(v), max(v)
    return f'{lo:.2f}' if abs(hi - lo) < 0.005 else f'{lo:.2f}-{hi:.2f}'


def main():
    m = F.get()
    out = collect(m)
    print('| family | units seen | cash part, bp of price | derivative part, bp of notional |')
    print('|---|---|---|---|')
    for fam in sorted(out):
        e = out[fam]
        print(f"| {fam} | {e['n']} | {rng(e['cash'])} | {rng(e['deriv'])} |")


if __name__ == '__main__':
    main()
