"""The instrument universe and run constants, prepared before the run (plain Python).

Everything here is path-independent: curve-role and index labels (shared with the scenario
generator), the opening contracts, the candidate *schedules* at each decision date (rates are
set in the run), the CSA table.  BondPortfolio generates schedules here, outside the model,
because a formula cannot drive another model's inputs (X-DERIV platform gap).

Calendar: node m is the last day of calendar month m after 2024-12-31 (base date); model
month t runs from node t to node t + 1; decisions close months t with (t + 1) % 12 == 0.
"""
from __future__ import annotations

import numpy as np

from almcore import marketlib as mkl, scenariolib as scl
from almcore.assetlib import Labels, books, sched
from almcore.portfoliolib import CSA, CSATable

BASE = 45657                     # 2024-12-31
CCYS = ('USD', 'EUR')
USD, EUR = 0, 1
ROLES = ('USD.OIS', 'USD.IDX3M', 'EUR.OIS', 'EUR.USDcsa', 'EUR.IDX3M', 'A.CORP.USD',
         'BBB.CORP.USD')
INDICES = (mkl.IndexDef('USD3M', 'USD.IDX3M', 'USD', 'UnitedStates.Settlement'),
           mkl.IndexDef('EUR3M', 'EUR.IDX3M', 'EUR', 'TARGET'))
JOINT = ('TARGET', 'UnitedStates.Settlement')
CSAS = CSATable((CSA(0, 'CPTY1 (asset-level hedges)', USD), CSA(1, 'CPTY2 (portfolio swaps)', USD)))
NS = CSAS.n
BOND_TENORS = (2, 5, 10, 20, 30)
BOND_ROLES = ('USD.OIS', 'A.CORP.USD', 'BBB.CORP.USD')
SWAP_TENORS = (2, 5, 10, 20, 30)
# candidate layout (fixed order; the strategy reads it)
C_BOND = slice(0, 15)
C_EURPKG = 15
C_USDSWAP = slice(16, 21)
C_EURSWAP = slice(21, 26)
C_FXFWD = 26
N_CAND = 27

USD_KW = dict(cal='UnitedStates.Settlement', bdc='ModifiedFollowing')
EUR_KW = dict(cal='TARGET', bdc='ModifiedFollowing')


def labels():
    return Labels(CCYS, ROLES, INDICES, BASE, 'USD')


def serial(y, m, d):
    return sched.serial(y, m, d)


def _add_years(s, y):
    d = scl.serial_to_date(s)
    return sched.serial(d.year + y, d.month, min(d.day, 28))


def _add_months(s, n):
    d = scl.serial_to_date(s)
    y, m = divmod(d.month - 1 + n, 12)
    return sched.serial(d.year + y, m + 1, min(d.day, 28))


def bond(ccy, disc, eff, years, coupon, zs=0.0, tenor='6M', rank=10, months=0, label=None):
    kw = USD_KW if ccy == 'USD' else EUR_KW
    term = _add_months(_add_years(eff, years), months)
    return dict(type='BOND', ccy=ccy, disc=disc, tenor=tenor, dc='Thirty360.BondBasis',
                coupon=coupon, zs=zs, effective=eff, termination=term, liq_rank=rank,
                label=label or f'{ccy} bond {years}y {disc}', **kw)


def frn(eff, years, spread, zs, rank=5, months=0):
    return dict(type='FRN', ccy='USD', disc='USD.OIS', index='USD3M', tenor='3M', dc='Actual360',
                spread=spread, zs=zs, effective=eff, termination=_add_months(_add_years(eff, years), months),
                liq_rank=rank, label=f'USD FRN {years}y', **USD_KW)


def irs(ccy, eff, years, rate, payer, ns, months=0):
    kw = USD_KW if ccy == 'USD' else EUR_KW
    disc = 'USD.OIS' if ccy == 'USD' else 'EUR.USDcsa'          # collateralised in USD
    return dict(type='IRS', ccy=ccy, disc=disc, payer=payer, fixed_rate=rate,
                fixed_tenor='6M' if ccy == 'USD' else '1Y', fixed_dc='Thirty360.BondBasis',
                float_tenor='3M', float_dc='Actual360', index=f'{ccy}3M', effective=eff,
                termination=_add_months(_add_years(eff, years), months), netting_set=ns,
                liq_rank=99, label=f'{ccy} {"payer" if payer else "receiver"} IRS {years}y', **kw)


def xccy(eff, years, eur_nominal, usd_nominal, months=0):
    term = _add_months(_add_years(eff, years), months)
    x = dict(type='XCCY')
    x['rec'] = dict(ccy='USD', disc='USD.OIS', index='USD3M', tenor='3M', nominal=usd_nominal,
                    spread=0.0, effective=eff, termination=term, **USD_KW)
    x['pay'] = dict(ccy='EUR', disc='EUR.USDcsa', index='EUR3M', tenor='3M', nominal=eur_nominal,
                    spread=-0.0015, effective=eff, termination=term, **EUR_KW)
    return x


def fxfwd(date, fwd, ns=0):
    """Sell 1 EUR forward for ``fwd`` USD (the USD flow is the 'rate' reprice sets)."""
    return dict(type='FXFWD', rec_ccy='USD', rec_amt=fwd, pay_ccy='EUR', pay_amt=1.0,
                rec_disc='USD.OIS', pay_disc='EUR.USDcsa', date=date, par_leg='rec',
                netting_set=ns, liq_rank=99, label='FX fwd sell EUR 1y')


def hedged_eur_bond(eff, years, coupon, zs, fx0, ns=0, rank=8, months=0):
    """A foreign bond with its FX hedge as one tradable unit: EUR bond + XCCY (receive USD3M on
    fx0 USD, pay EUR3M-15bp on 1 EUR) -- the EUR principal is hedged, the fixed EUR rate
    stays an EUR rate exposure (closed by EUR swaps)."""
    b = bond('EUR', 'EUR.USDcsa', eff, years, coupon, zs, tenor='1Y', months=months)
    return dict(type='PKG', family='HEDGED_FX_BOND', parts=[(b, 1.0), (xccy(eff, years, 1.0, fx0, months), 1.0)],
                netting_set=ns, liq_rank=rank, label=f'EUR bond {years}y + XCCY')


def fx_hedged_bond(eff, years, coupon, zs, fwd_date, fwd, ns=0, rank=9):
    """A foreign bond with a 1y FX forward on its principal (the forward matures first; the
    strategy re-hedges with FX forward packages)."""
    b = bond('EUR', 'EUR.USDcsa', eff, years, coupon, zs, tenor='1Y')
    return dict(type='PKG', family='FX_FWD_BOND', parts=[(b, 1.0), (fxfwd(fwd_date, fwd, ns), 1.0)],
                netting_set=ns, liq_rank=rank, label=f'EUR bond {years}y + FX fwd')


def asset_swap(eff, years, coupon, zs, ns=0, rank=7):
    b = bond('USD', 'USD.OIS', eff, years, coupon, zs)
    s = irs('USD', eff, years, coupon, True, ns)
    s.pop('netting_set')
    return dict(type='PKG', family='ASSET_SWAP', parts=[(b, 1.0), (s, 1.0)], netting_set=ns,
                liq_rank=rank, label=f'USD bond {years}y + payer IRS')


def opening_contracts():
    """The shipped-size opening book: 18 tradable units, 6 families, two currencies."""
    old = serial(2023, 12, 29)
    new = serial(2025, 1, 3)
    recent = serial(2024, 11, 15)
    out = [bond('USD', 'USD.OIS', old, y, c, rank=4) for y, c in ((3, 0.041), (6, 0.042), (11, 0.043), (21, 0.045), (31, 0.046))]
    out += [bond('USD', 'A.CORP.USD', old, y, c, rank=6) for y, c in ((4, 0.050), (8, 0.052), (16, 0.054))]
    out += [bond('USD', 'BBB.CORP.USD', old, y, c, rank=7) for y, c in ((6, 0.058), (11, 0.060))]
    out += [frn(recent, 3, 0.009, 0.008), frn(recent, 5, 0.011, 0.010)]
    out.append(asset_swap(recent, 8, 0.043, 0.005))
    out.append(hedged_eur_bond(new, 7, 0.031, 0.004, 1.08))
    out.append(fx_hedged_bond(new, 4, 0.029, 0.003, _add_years(new, 1), 1.10))
    out += [irs('USD', recent, 10, 0.040, False, 1), irs('USD', recent, 20, 0.041, False, 1),
            irs('EUR', new, 10, 0.026, False, 1)]
    return out


def opening_weights():
    w = [6, 6, 8, 8, 6, 5, 5, 5, 4, 4, 4, 4, 5, 5, 4, 4, 2, 2]
    return np.asarray(w, dtype=float)


def node_date(m):
    return scl.node_date(BASE, m)


def spot_date(d):
    return sched.joint_advance(JOINT, int(d), 2)


def spot_days(n_nodes):
    """Days from node m's date to its FX spot date, m = 0..n_nodes-1 (path-independent)."""
    return np.array([spot_date(node_date(m)) - node_date(m) for m in range(n_nodes)], dtype=np.int64)


def decision_months(T):
    return [t for t in range(T - 1) if (t + 1) % 12 == 0]


def candidate_contracts(t):
    """Candidates at the close of month t (node t + 1), starting at its spot date; coupons and
    the FX forward rate are placeholders set to par in the run (books.reprice)."""
    eff = spot_date(node_date(t + 1))
    out = [bond('USD', r, eff, y, 0.0, rank=4 if r == 'USD.OIS' else 6, label=f'USD bond {y}y {r}')
           for r in BOND_ROLES for y in BOND_TENORS]
    out.append(hedged_eur_bond(eff, 10, 0.0, 0.0, 1.08))
    out += [irs('USD', eff, y, 0.0, False, 1) for y in SWAP_TENORS]
    out += [irs('EUR', eff, y, 0.0, False, 1) for y in SWAP_TENORS]
    fx = fxfwd(_add_years(eff, 1), 0.0, 0)
    out.append(dict(type='PKG', family='FXFWD', parts=[(fx, 1.0)], netting_set=0, liq_rank=99,
                    label='FX fwd sell EUR 1y'))
    assert len(out) == N_CAND
    return out


def template_books(T, lab=None):
    lab = lab or labels()
    return {t: books.prepare(candidate_contracts(t), lab) for t in decision_months(T)}


def opening_book(lab=None):
    return books.prepare(opening_contracts(), lab or labels())


# ------------------------------------------------------------------------------ W1 scale

FAMILY_MIX = (('gov', 0.30), ('A', 0.20), ('BBB', 0.15), ('FRN', 0.10), ('ASW', 0.08),
              ('EURHEDGED', 0.07), ('IRS_USD', 0.06), ('IRS_EUR', 0.04))


def scaled_contracts(n, seed=20261202, terms=(12, 361)):
    """A synthetic opening book of ``n`` tradable units in the family mix above: remaining
    terms 1-30 years in whole months, issue dates from a small set (so schedules repeat in
    the cache), coupons and spreads drawn per unit.  Coupons are set after preparation with
    ``books.reprice`` (schedules are generated at a placeholder rate)."""
    rng = np.random.default_rng(seed)
    names = [f for f, _ in FAMILY_MIX]
    p = np.array([w for _, w in FAMILY_MIX])
    fam = rng.choice(len(names), size=n, p=p / p.sum())
    issue = [serial(2020, 1, 15), serial(2022, 7, 15), serial(2024, 10, 15)]
    out, rates = [], []
    for i in range(n):
        f = names[fam[i]]
        eff = issue[int(rng.integers(0, 3))]
        rem = int(rng.integers(terms[0], terms[1]))             # remaining months at t0
        age = (BASE - eff) // 30
        months = rem + age
        y, mo = divmod(months, 12)
        c = float(rng.uniform(0.025, 0.06))
        zs = float(rng.uniform(0.0, 0.01))
        if f in ('gov', 'A', 'BBB'):
            role = {'gov': 'USD.OIS', 'A': 'A.CORP.USD', 'BBB': 'BBB.CORP.USD'}[f]
            out.append(bond('USD', role, eff, y, 0.04, zs if f == 'gov' else 0.0, months=mo,
                            rank=4 if f == 'gov' else 6))
        elif f == 'FRN':
            out.append(frn(issue[2], max(1, rem // 12), float(rng.uniform(0.005, 0.015)), zs))
            c = None
        elif f == 'ASW':
            pk = asset_swap(issue[2], max(1, rem // 12), 0.04, zs)
            out.append(pk)
        elif f == 'EURHEDGED':
            out.append(hedged_eur_bond(serial(2025, 1, 3), max(1, rem // 12), 0.04, zs, 1.08))
        elif f == 'IRS_USD':
            out.append(irs('USD', issue[2], max(1, rem // 12), 0.04, bool(rng.integers(0, 2)), 1))
        else:
            out.append(irs('EUR', serial(2025, 1, 3), max(1, rem // 12), 0.03, bool(rng.integers(0, 2)), 1))
        rates.append(c)
    return out, rates


def scaled_book(n, seed=20261202, lab=None, chunk=500, rem=(12, 361)):
    """Prepare the scaled book in chunks (BondPortfolio is called once per chunk) and set the
    drawn coupons.  ``rem=(361, 481)`` gives a book that stays live for the whole 30-year run
    (the sustained proxy: no unit matures inside the horizon)."""
    cons, rates = scaled_contracts(n, seed, rem)  # rem = range of remaining terms
    lab = lab or labels()
    parts = []
    for i in range(0, n, chunk):
        b = books.prepare(cons[i:i + chunk], lab)
        sched.save_cache()
        parts.append(books.reprice(b, rates[i:i + chunk]))
    return books.concat(parts)
