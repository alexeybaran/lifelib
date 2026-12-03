from common import *
from almcore.portfoliolib import strategy as S
from almcore.mandate.xmandate import decision_data
from dataclasses import replace
def traded(pl, f):
    b = float(np.sum(np.abs(pl.buy_units * pl.buy_cash) * f[pl.buy_ccy])) if len(pl.buy_rows) else 0.0
    s = float(np.sum(np.abs(pl.sell_units * pl.sell_cash) * f[pl.sell_ccy])) if len(pl.sell_units) else 0.0
    return b, s
for s_, r, t in [(0, 0, 11), (0, 0, 23), (0, 1, 11), (0, 1, 23), (0, 29, 23), (0, 30, 23), (9003, 30, 23), (1, 1, 11)]:
    P = m.Path[s_]; R = P.Run[r]
    inp = R.Decision[t].inputs()
    st0 = R.strategy()
    f = np.asarray(inp.fx)
    out = {}
    for basis in ('net', 'traded'):
        cls = type(st0)
        st = cls(dict(st0.params, turnover_basis=basis))
        pl = st.decide(inp, trial=R.trial_id(), k=R.decision_index(t))
        out[basis] = pl
    md = st0.mandate(inp.settings.codes)
    from almcore.portfoliolib.decision import to_mandate_objects
    state, cands, liab, mkt = to_mandate_objects(inp)
    D = decision_data(md.params, state, cands, liab, mkt)
    cap = md.params.turnover_max * D.base
    line = f"s={s_} r={r} t={t} {out['net'].method}: base={D.base:,.0f} cap(25%)={cap:,.0f} free_cash={D.free_cash:,.0f} floor={inp.floor:,.0f} | "
    for basis, pl in out.items():
        b, s = traded(pl, f)
        line += f"{basis}: bought {b:,.0f} sold {s:,.0f} buys+sales {b+s:,.0f} ({(b+s)/D.base:.1%}) min(b,s) {min(b,s)/D.base:.1%} | "
    print(line, flush=True)
