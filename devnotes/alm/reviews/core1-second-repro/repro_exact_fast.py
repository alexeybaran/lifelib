from common import *
for s in (0, F.STRESS_DEC_ID, F.STRESS_MID_ID):
    for t in (11, 23, 35):
        a, b = m.Path[s].Run[1].plan(t), m.Path[s].Run[18].plan(t)
        def key(p):
            return dict(((int(c), int(r)), float(u)) for c, r, u in zip(p.sell_cohort, p.sell_row, p.sell_dq))
        ka, kb = key(a), key(b)
        ds = max([abs(ka.get(k, 0) - kb.get(k, 0)) for k in set(ka) | set(kb)] or [0])
        same_buy = np.array_equal(a.buy_rows, b.buy_rows)
        db = np.abs(a.buy_units - b.buy_units).max() if same_buy and len(a.buy_units) else float('nan')
        print(f's={s} t={t} fast/exact: same buy rows={same_buy} max|dbuy|={db:.2e} sells {len(ka)}/{len(kb)} max|dsell|={ds:.2e} '
              f'fx {np.round(a.fx_amount,2)} vs {np.round(b.fx_amount,2)} cash(35) diff={np.abs(m.Path[s].Run[1].cash(35)-m.Path[s].Run[18].cash(35)).max():.2e}')
