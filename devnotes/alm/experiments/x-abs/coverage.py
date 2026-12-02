"""Which waterfall branches a scenario exercises (oracle), so the parity tests cover them."""
import sys

import absparams as P
import market as M
import oracle as O
import pool as L


def branches(pool, s, cdr_mult=1.0):
    old = P.CDR_BASE
    P.CDR_BASE = old * cdr_mult
    try:
        loans = O.loans_of(pool)
        P0 = sum(x['bal0'] for x in loans)
        mr, idx, _ = (list(x) for x in M.view(M.curves(s), -1))
        st0 = [(x['bal0'], x['cpn0'], 0.0, [0.0] * P.LAG) for x in loans]
        rows, _ = O.pool_rows(loans, 0, st0, mr, idx)
        cash, resid, wst = O.waterfall(rows, 0, O.closing_state(P0), P0, idx)
    finally:
        P.CDR_BASE = old
    fail = next((w for w in range(1, P.NW) if wst[w]['failed']), None)
    call = next((w for w in range(1, P.NW) if wst[w]['called']), None)
    wd = [w for w in range(1, P.NW) if wst[w].get('wd', 0.0) > wst[w - 1].get('wd', 0.0)]
    draws = [w for w in range(1, P.NW) if wst[w]['res'] < wst[w - 1]['res'] - 1e-9 and not wst[w]['called']]
    unpaid = [w for w in range(1, P.NW) if max(wst[w]['unpaid']) > 1e-9]
    return {'trigger_fail': fail, 'call': call, 'reserve_falls': len(draws),
            'unpaid_months': len(unpaid), 'writedown_months': len(wd),
            'B_final': wst[P.N_MONTHS]['bal'][3]}


if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    p = L.make_pool(n)
    for s in (0, 1, 2):
        for m in (1.0, 6.0, 15.0):
            print(s, m, branches(p, s, m))
