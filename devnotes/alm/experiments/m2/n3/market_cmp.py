"""N3 element 11 fact: the valuation-date curve as each side reads it.
Liability: the compiled liability model's Market[0, 1, -1] (DV01's Market Space on the lifelib G2++
ESG): price(m) and rate(tenor, f). Asset: the captured path-0 context at node 0 (ctx(-1),
almcore.marketlib.MarketContext): df_month(USD.OIS, m) and annual_rate_months(USD.OIS, tenor, f),
which Milestone I's own liability adapter read (core/model/cells_market.py: price, rate).
-> results/market_cmp.json (not timed)"""
import json
import sys
import threading

import nenv
import numpy as np


def main(out):
    import env
    import pathdata
    import nlink
    L = nlink.load_sec(nenv.LIAB_BUILD, nenv.BOOKS[14])
    mk = L.Market[0, 1, -1]
    path = pathdata.PathData(env.CAPTURE, 0)
    c = path.ctx(-1)
    k = path.info.role_index['USD.OIS']
    M = 558                  # the small spec: curve months [0, 559), rate forwards [0, 497)
    p_l = np.array([mk.price(m) for m in range(M + 1)])
    p_a = np.array([c.df_month(k, m) for m in range(M + 1)])
    r_l = np.array([[mk.rate(ten, f) for f in range(0, 481, 12)] for ten in (12, 60)])
    r_a = np.array([[c.annual_rate_months(k, ten, f) for f in range(0, 481, 12)] for ten in (12, 60)])
    rel = lambda a, b: float(np.max(np.abs(a - b) / np.abs(b)))
    out.update(
        price_months=M + 1, price_bit_equal=int(np.sum(p_l == p_a)), price_max_rel=rel(p_l, p_a),
        rate_points=int(r_l.size), rate_bit_equal=int(np.sum(r_l == r_a)), rate_max_rel=rel(r_l, r_a),
        rate_max_abs=float(np.max(np.abs(r_l - r_a))),
        asset_context=dict(type=type(c).__name__, roles=dict(path.info.role_index),
                           currencies=list(path.info.currencies), date_node0=int(c.date)),
        sample=dict(price_120=[p_l[120], p_a[120]], rate60_f0=[r_l[1, 0], r_a[1, 0]]))


if __name__ == '__main__':
    sys.setrecursionlimit(20_000)
    threading.stack_size(268_435_455)
    out = {}
    th = threading.Thread(target=main, args=(out,))
    th.start()
    th.join()
    (nenv.HERE / 'results' / 'market_cmp.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
