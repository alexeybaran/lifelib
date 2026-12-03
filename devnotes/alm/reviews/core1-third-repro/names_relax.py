exec(open('names_equiv.py').read().split("rng = np.random")[0])
fx = np.array([1.0, 1.1])
for (n_iss, bn, tol, turn, lim_, cash, deriv) in [(10, 20, 0.5, 0.1, False, None, False), (11, 20, 0.5, 0.1, False, None, False)]:
    rng = np.random.default_rng(7)
    inp = TM.inputs(C=2, cash=np.array([3e5, 5e4]), cand=TM.pool(fx, 2, 2, n_iss=n_iss))
    md = TM.mandate(kr_tol_rel=tol, allow_derivatives=deriv, turnover_max=turn, buy_names=bn)
    ps = lp_decide(md, inp, pricing=0)
    pd = lp_decide(md.with_rule('names', r_names_dense), inp, pricing=0)
    print(sorted(ps.diagnostics.keys()))
    for nm, p in (('sparse', ps), ('dense', pd)):
        v = np.abs(p.buy_units * inp.cand.v[p.buy_rows])
        print(nm, p.status, 'relaxation', p.diagnostics.get('relaxation'), 'bought', round(v.sum()), 'max share', round(v.max() / v.sum(), 4), 'n', len(v), 'obj', p.diagnostics.get('obj', p.diagnostics.get('objective_terms')))
