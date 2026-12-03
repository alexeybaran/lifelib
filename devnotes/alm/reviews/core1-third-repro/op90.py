from common import *
from dataclasses import replace
from almcore.portfoliolib import decision as dec
P = m.Path[0]
for r in (24, 25):
    R = P.Run[r]
    for t in (11, 23):
        inp0 = R.Decision[t].inputs()
        vp = R.value_pre(t)
        st = R.strategy()
        for oc in (0.7, 0.8, 0.9):
            inp = replace(inp0, floor=oc * vp)
            pl = st.decide(inp, trial=R.trial_id(), k=R.decision_index(t))
            la = dec.liquidity_after(inp, pl)
            h = inp.held
            sold = np.zeros(h.n)
            key = {(int(c), int(rw)): i for i, (c, rw) in enumerate(zip(h.cohort, h.row))}
            for c, rw, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
                sold[key[(int(c), int(rw))]] += u
            left = np.maximum(h.free - sold, 0)
            # relief of a unit: proceeds (value) less the window receipts it gives up
            val = h.v * np.asarray(inp.fx)[h.ccy]
            relief = val - h.wcf
            cash_left = float(left[(val > 0)] @ val[(val > 0)])
            relief_left = float(left[relief > 0] @ relief[relief > 0])
            print(f"r={r} t={t} op_cash={oc:.0%} floor={oc*vp:,.0f} value_pre={vp:,.0f}: {pl.method} status={pl.status} liq_after={la['liquidity']:,.0f} buffer_post={la['buffer']:,.0f} gap(check)={la['gap']:,.0f} gap(diag)={pl.diagnostics.get('floor_gap', 0):,.0f} "
                  f"free value left={cash_left:,.0f} positive relief left={relief_left:,.0f} relaxation={pl.diagnostics.get('relaxation')}")
