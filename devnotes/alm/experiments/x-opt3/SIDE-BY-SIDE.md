# The same three constraints in every candidate

Key-rate match by currency and tenor (soft, banded); an issuer limit as a grouped sum over
held units and candidates; turnover. Abridged from `cands/*.py`; `c`, `h` are the candidate
and holding attribute arrays, `hs` the sellable holdings, `sold` units sold per holding (a
group's share x free units).

**almopt (X-OPT2's layer)** — labels resolved per index; group sums align by label.
```python
m.subject_to('kr', A.kr @ V.post == m.const(D.krk, D.L_kr), soft=p.kr_penalty, band=band)
m.subject_to('limit.issuer', (A.inv * V.post).sum(by='issuer').drop([0, 1]), lo=0, hi=0.03 * base)
m.subject_to('turnover', (A.absinv * V.traded).sum() <= p.turnover_max * base)
```

**minimal own layer (`minlayer/mini.py`)** — sparse matrices per block; labels checked, never aligned.
```python
post = lambda ac, ah, lab=None: m.const(h.q @ ah, lab) + ac.T @ buy + H(ah).T @ dheld
m.subject_to('kr', post(c.kr, h.kr, KR) == R.L_kr, soft=p.kr_penalty, band=R.band)
e = ((c.inv * buy).sum(by=c.issuer, keys=keys) + (H(h.inv) * dheld).sum(by=H(h.issuer), keys=keys)
     + m.const(h.inv * h.q).sum(by=h.issuer, keys=keys))
m.subject_to('limit.issuer', e, lo=lo, hi=hi)
m.subject_to('turnover', c.absinv @ buy + H(h.absinv) @ sold <= p.turnover_max * R.base)
```

**CVXPY** — matrix algebra; group sums through 0/1 matrices the user builds (`onehot`, 6 lines).
```python
cons['kr'] = c.kr.T @ buy + h.kr[hs].T @ dheld + h.q @ h.kr + under - over == R.L_kr
Gc, Gh = onehot(c.issuer, keys, nc), onehot(h.issuer, keys, nh)
cons['limit.issuer'] = Gc @ cp.multiply(c.inv, buy) + Gh[:, hs] @ cp.multiply(h.inv[hs], dheld) + Gh @ (h.inv * h.q) <= hi
cons['turnover'] = c.absinv @ buy + h.absinv[hs] @ sold <= p.turnover_max * R.base
# duals: cons['kr'].dual_value is an array; names come from the user's label lists
```

**PyOptInterface, OR-tools model_builder / MathOpt, python-mip, Pyomo** — one named row at a
time from numpy coefficient arrays (`cands/rowwise.py`, shared; per library only the call that
adds a row differs: `add_linear_constraint(ScalarAffineFunction(coefs, idx), Eq, rhs, name=)`,
`LinearExpr.weighted_sum`, `fast_sum`, `LinExpr(variables, coeffs)`, `quicksum`).
```python
for j, nm in enumerate(names.kr(R)):                       # 'kr[EUR,10y]'
    bc, bs, pre = post(h.kr[:, j], c.kr[:, j])            # coefficient arrays + pre-trade constant
    out.append((nm, 'eq', dict(buy=bc, sellh=bs, under=e_j, over=-e_j), R.L_kr[j] - pre))
for k, lo_, hi_ in zip(*limit_rows(R, issuer_limit)):
    bc, bs, pre = post(h.inv, c.inv, h.issuer == k, c.issuer == k)
    out.append((f'limit.issuer[{k}]', 'le', dict(buy=bc, sellh=bs), hi_ - pre))
out.append(('turnover', 'le', dict(buy=c.absinv, sellh=h.absinv[hs] * w), p.turnover_max * R.base))
```

**PuLP** (highspy's `addConstr` alike) — one expression object per row, terms from generators.
```python
for j, nm in enumerate(names.kr(R)):
    prob += post(h.kr[:, j], c.kr[:, j]) + under[j] - over[j] == R.L_kr[j], nm   # name mangled: kr_EUR,10y_
for k, l_, u_ in zip(*limit_rows(R, lim)):
    e = post(h.inv, c.inv, np.nonzero(h.issuer == k)[0], np.nonzero(c.issuer == k)[0])
    prob += e <= u_, f'limit.issuer[{k}]'
prob += lsum(c.absinv, buy) + lsum(h.absinv[hs] * w, [sell[g] for g in h.grp[hs]]) <= tmax, 'turnover'
```

**linopy** — xarray coordinates; under the default (legacy) semantics a mismatch of
equal-sized coordinates is aligned **by position** (see hazards); explicit `join=` or `.sel`.
```python
m.add_constraints(post(h.kr, c.kr, 'krk') + under - over == xr.DataArray(R.L_kr, dims='krk', coords=...), name='kr')
e = ((Cd(c.inv) * buy).groupby(Cd(c.issuer).rename('issuer')).sum()
     .add((Hd(h.inv) * d_held).groupby(Hd(h.issuer).rename('issuer')).sum(), join='outer'))
m.add_constraints(e.sel(issuer=keys) + pre <= hi, name='limit.issuer')
m.add_constraints((Cd(c.absinv) * buy).sum() + (Hd(h.absinv) * sold).sum() <= tmax, name='turnover')
```

**No layer (scipy / highspy `passModel`, `cands/matrices.py`)** — the user builds the CSC
matrix: one block-row per constraint group, names kept in a parallel list.
```python
Bc, Bs, pre = post(h.kr, c.kr)                              # [k x nc], [k x ng] sparse, [k]
add(Bc, Bs, [(j, o_un + j, 1.0) for j in range(CJ)] + [(j, o_ov + j, -1.0) for j in range(CJ)],
    R.L_kr - pre, R.L_kr - pre, names.kr(R))
G_c, G_h = onehot(...), onehot(...)
add(G_c @ sp.diags(c.inv), G_h @ sp.diags(h.inv) @ Pd, (), lo - G_h @ (h.inv * h.q), hi - ..., names)
add(sp.csr_matrix(c.absinv[None, :]), sp.csr_matrix((P.T @ h.absinv)[None, :]), (), -INF, tmax, ['turnover'])
```
