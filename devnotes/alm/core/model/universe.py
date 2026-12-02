"""The instrument universe and run constants, prepared before the run (plain Python).

Everything here is path-independent and **named**: currencies, curve roles, indices, netting
sets, issuers, ratings and sectors are names on the contracts; books are attached to a
scenario set (names resolved) inside the model.  BondPortfolio generates schedules here,
outside the model (a formula cannot drive another model's inputs).

Calendar: node m is the last day of calendar month m after 2024-12-31 (base date); model
month t runs from node t to node t + 1; a decision at the close of month t trades at node t + 1.
"""
from __future__ import annotations

import numpy as np

from almcore import marketlib as mkl, scenariolib as scl
from almcore.assetlib import Conventions, books, sched
from almcore.portfoliolib import CSA, CSATable

BASE = 45657                     # 2024-12-31
CCYS = ('USD', 'EUR')
INDICES = (mkl.IndexDef('USD3M', 'USD.IDX3M', 'USD', 'UnitedStates.Settlement'),
           mkl.IndexDef('EUR3M', 'EUR.IDX3M', 'EUR', 'TARGET'))
JOINT = ('TARGET', 'UnitedStates.Settlement')
# CPTY3: a CSA in EUR, a non-reporting currency (EUR swaps are margined there; their
# discount role stays the contract's own data)
CSAS = CSATable((CSA('CPTY1', 'USD'), CSA('CPTY2', 'USD'), CSA('CPTY3', 'EUR')))
SPREADS = (('AA.CORP', 0.0060), ('A.CORP', 0.0100), ('BBB.CORP', 0.0180))
FIXED_ISSUERS = ('UST', 'BUND')  # coded first at every decision (limits name them as exempt)
RATING_ROLE = {'GOV': 'USD.OIS', 'AA': 'AA.CORP.USD', 'A': 'A.CORP.USD', 'BBB': 'BBB.CORP.USD'}
KEY_TENORS = (2, 5, 10, 20, 30)
BOND_TENORS = (2, 3, 5, 7, 10, 15, 20, 25, 30)

USD_KW = dict(cal='UnitedStates.Settlement', bdc='ModifiedFollowing')
EUR_KW = dict(cal='TARGET', bdc='ModifiedFollowing')


def conventions():
    return Conventions(INDICES, BASE)


def serial(y, m, d):
    return sched.serial(y, m, d)


def _add_years(s, y):
    d = scl.serial_to_date(s)
    return sched.serial(d.year + y, d.month, min(d.day, 28))


def _add_months(s, n):
    d = scl.serial_to_date(s)
    y, m = divmod(d.month - 1 + n, 12)
    return sched.serial(d.year + y, m + 1, min(d.day, 28))


# ------------------------------------------------------------------------------ contracts

def bond(ccy, disc, eff, years, coupon, zs=0.0, tenor='6M', rank=10, months=0, label=None,
         issuer=None, rating=None, sector=None):
    kw = USD_KW if ccy == 'USD' else EUR_KW
    term = _add_months(_add_years(eff, years), months)
    return dict(type='BOND', ccy=ccy, disc=disc, tenor=tenor, dc='Thirty360.BondBasis',
                coupon=coupon, zs=zs, effective=eff, termination=term, liq_rank=rank,
                issuer=issuer, rating=rating, sector=sector, par=('pvc', 1.0),
                label=label or f'{ccy} bond {years}y {disc}', **kw)


def frn(eff, years, spread, zs, rank=5, months=0, issuer='FRN-ISS', rating='A'):
    return dict(type='FRN', ccy='USD', disc='USD.OIS', index='USD3M', tenor='3M', dc='Actual360',
                spread=spread, zs=zs, effective=eff,
                termination=_add_months(_add_years(eff, years), months), liq_rank=rank,
                issuer=issuer, rating=rating, sector='FIN', label=f'USD FRN {years}y', **USD_KW)


def irs(ccy, eff, years, rate, payer, ns, months=0):
    kw = USD_KW if ccy == 'USD' else EUR_KW
    disc = 'USD.OIS' if ccy == 'USD' else 'EUR.USDcsa'          # collateralised in USD
    return dict(type='IRS', ccy=ccy, disc=disc, payer=payer, fixed_rate=rate,
                fixed_tenor='6M' if ccy == 'USD' else '1Y', fixed_dc='Thirty360.BondBasis',
                float_tenor='3M', float_dc='Actual360', index=f'{ccy}3M', effective=eff,
                termination=_add_months(_add_years(eff, years), months), netting_set=ns,
                liq_rank=99, sector='DERIV', par=('pv', 0.0),
                label=f'{ccy} {"payer" if payer else "receiver"} IRS {years}y', **kw)


def xccy(eff, years, eur_nominal, usd_nominal, months=0):
    term = _add_months(_add_years(eff, years), months)
    x = dict(type='XCCY')
    x['rec'] = dict(ccy='USD', disc='USD.OIS', index='USD3M', tenor='3M', nominal=usd_nominal,
                    spread=0.0, effective=eff, termination=term, **USD_KW)
    x['pay'] = dict(ccy='EUR', disc='EUR.USDcsa', index='EUR3M', tenor='3M', nominal=eur_nominal,
                    spread=-0.0015, effective=eff, termination=term, **EUR_KW)
    return x


def fxfwd(date, fwd, ns='CPTY1', sell_eur=True):
    """Sell (or buy) 1 EUR forward for ``fwd`` USD (the USD flow is the rate reprice sets)."""
    s = 1.0 if sell_eur else -1.0
    return dict(type='FXFWD', rec_ccy='USD', rec_amt=s * fwd, pay_ccy='EUR', pay_amt=s * 1.0,
                rec_disc='USD.OIS', pay_disc='EUR.USDcsa', date=date, par_leg='rec',
                netting_set=ns, liq_rank=99, label=f'FX fwd {"sell" if sell_eur else "buy"} EUR')


def hedged_eur_bond(eff, years, coupon, zs, fx0, ns='CPTY1', rank=8, months=0, issuer='BUND',
                    rating='GOV'):
    """A foreign bond with its FX hedge as one tradable unit (asset-level hedge): EUR bond +
    XCCY (receive USD3M on fx0 USD, pay EUR3M - 15bp on 1 EUR)."""
    b = bond('EUR', 'EUR.USDcsa', eff, years, coupon, zs, tenor='1Y', months=months)
    return dict(type='PKG', family='HEDGED_FX_BOND', parts=[(b, 1.0), (xccy(eff, years, 1.0, fx0, months), 1.0)],
                netting_set=ns, liq_rank=rank, issuer=issuer, rating=rating, sector='GOV',
                par=('leg0', 1.0), label=f'EUR bond {years}y + XCCY')


def fx_hedged_bond(eff, years, coupon, zs, fwd_date, fwd, ns='CPTY1', rank=9):
    b = bond('EUR', 'EUR.USDcsa', eff, years, coupon, zs, tenor='1Y')
    return dict(type='PKG', family='FX_FWD_BOND', parts=[(b, 1.0), (fxfwd(fwd_date, fwd, ns), 1.0)],
                netting_set=ns, liq_rank=rank, issuer='BUND', rating='GOV', sector='GOV',
                label=f'EUR bond {years}y + FX fwd')


def asset_swap(eff, years, coupon, zs, ns='CPTY1', rank=7, issuer='ASW-ISS', rating='A'):
    b = bond('USD', 'USD.OIS', eff, years, coupon, zs)
    s = irs('USD', eff, years, coupon, True, ns)
    s.pop('netting_set')
    return dict(type='PKG', family='ASSET_SWAP', parts=[(b, 1.0), (s, 1.0)], netting_set=ns,
                liq_rank=rank, issuer=issuer, rating=rating, sector='CORP',
                label=f'USD bond {years}y + payer IRS')


def opening_contracts():
    """The shipped-size opening book: 18 tradable units, 6 families, two currencies."""
    old = serial(2023, 12, 29)
    new = serial(2025, 1, 3)
    recent = serial(2024, 11, 15)
    out = [bond('USD', 'USD.OIS', old, y, c, rank=4, issuer='UST', rating='GOV', sector='GOV')
           for y, c in ((3, 0.041), (6, 0.042), (11, 0.043), (21, 0.045), (31, 0.046))]
    out += [bond('USD', 'A.CORP.USD', old, y, c, rank=6, issuer=f'A{i}', rating='A', sector='CORP')
            for i, (y, c) in enumerate(((4, 0.050), (8, 0.052), (16, 0.054)))]
    out += [bond('USD', 'BBB.CORP.USD', old, y, c, rank=7, issuer=f'B{i}', rating='BBB', sector='CORP')
            for i, (y, c) in enumerate(((6, 0.058), (11, 0.060)))]
    out += [frn(recent, 3, 0.009, 0.008), frn(recent, 5, 0.011, 0.010)]
    out.append(asset_swap(recent, 8, 0.043, 0.005))
    out.append(hedged_eur_bond(new, 7, 0.031, 0.004, 1.08))
    out.append(fx_hedged_bond(new, 4, 0.029, 0.003, _add_years(new, 1), 1.10))
    out += [irs('USD', recent, 10, 0.040, False, 'CPTY2'), irs('USD', recent, 20, 0.041, False, 'CPTY2'),
            irs('EUR', new, 10, 0.026, False, 'CPTY3')]
    return out


def opening_weights():
    w = [6, 6, 8, 8, 6, 5, 5, 5, 4, 4, 4, 4, 5, 5, 4, 4, 2, 2]
    return np.asarray(w, dtype=float)


# ------------------------------------------------------------------------------ calendar

def node_date(m):
    return scl.node_date(BASE, m)


def spot_date(d):
    return sched.joint_advance(JOINT, int(d), 2)


def spot_days(n_nodes):
    """Days from node m's date to its FX spot date, m = 0..n_nodes-1 (path-independent)."""
    return np.array([spot_date(node_date(m)) - node_date(m) for m in range(n_nodes)], dtype=np.int64)


def decision_months(T, every=12, v0=0):
    return [t for t in range(v0, T - 1) if (t + 1 - v0) % every == 0 and t + 1 > v0]


# ------------------------------------------------------------------------------ candidates

def candidate_contracts(t, n_issuers=8, tenors=BOND_TENORS, eur_tenors=(5, 10, 20)):
    """Candidates offered at the close of month t (trading at node t + 1, starting at its spot
    date); coupons and FX forward rates are placeholders set to par in the run.  Layout: USD
    government bonds (issuer UST) and corporate bonds of ``n_issuers`` issuers in each of AA /
    A / BBB at every tenor; EUR government bonds hedged by a cross-currency swap (asset-level
    hedge packages); USD and EUR par swaps, payer and receiver, at the key tenors (portfolio
    hedges); a one-year FX forward to buy and to sell EUR.  About 30 x n_issuers rows."""
    eff = spot_date(node_date(t + 1))
    out = [bond('USD', 'USD.OIS', eff, y, 0.0, rank=4, issuer='UST', rating='GOV', sector='GOV',
                label=f'UST {y}y') for y in tenors]
    for rating in ('AA', 'A', 'BBB'):
        role = RATING_ROLE[rating]
        for i in range(n_issuers):
            zs = 0.0005 * ((i * 7919) % 11) / 10.0          # issuer basis, deterministic
            out += [bond('USD', role, eff, y, 0.0, zs=zs, rank=6, issuer=f'{rating}{i:03d}',
                         rating=rating, sector='CORP' if i % 3 else 'FIN',
                         label=f'{rating}{i:03d} {y}y') for y in tenors]
    out += [hedged_eur_bond(eff, y, 0.0, 0.0, 1.08) for y in eur_tenors]
    for ccy in CCYS:
        for payer in (False, True):
            out += [irs(ccy, eff, y, 0.0, payer, 'CPTY2' if ccy == 'USD' else 'CPTY3')
                    for y in KEY_TENORS]
    for sell in (False, True):                       # order: buy EUR, then sell EUR
        fx = fxfwd(_add_years(eff, 1), 0.0, 'CPTY1', sell_eur=sell)
        out.append(dict(type='PKG', family='FXFWD', parts=[(fx, 1.0)], netting_set='CPTY1',
                        liq_rank=99, sector='DERIV', kind_code=3, par=('pv', 0.0),
                        label=fx['label']))
    return out


def template_books(T, every=12, n_issuers=8, conv=None, months=None):
    conv = conv or conventions()
    months = decision_months(T, every) if months is None else months
    return {t: books.prepare(candidate_contracts(t, n_issuers), conv) for t in months}


def opening_book(conv=None):
    return books.prepare(opening_contracts(), conv or conventions())


def par_rates(tpl, u0, u1):
    """Par rate of each package of a template from its values at coupon 0 and 1 (affine in
    the rate): the contract's ``par`` = (quantity, target), quantity 'pvc' (cash legs' value),
    'pv' (whole package) or 'leg0' (first leg)."""
    r = np.zeros(tpl.npkg)
    for p, c in enumerate(tpl.contracts):
        what, target = c.get('par', ('pv', 0.0))
        if what == 'pvc':
            q0, q1 = u0.pvc[p], u1.pvc[p]
        elif what == 'leg0':
            l = tpl.pk_leg[tpl.pk_lo[p]]
            q0, q1 = u0.lv[l], u1.lv[l]
        else:
            q0, q1 = u0.pv[p], u1.pv[p]
        r[p] = (target - q0) / (q1 - q0)
    return r


# ------------------------------------------------------------------------------ W1 scale

FAMILY_MIX = (('gov', 0.30), ('AA', 0.07), ('A', 0.15), ('BBB', 0.13), ('FRN', 0.10),
              ('ASW', 0.08), ('EURHEDGED', 0.07), ('IRS_USD', 0.06), ('IRS_EUR', 0.04))


def scaled_contracts(n, seed=20261202, terms=(12, 361), n_issuers=60):
    """A synthetic opening book of ``n`` tradable units in the family mix above: remaining
    terms in whole months from ``terms``; coupons and spreads drawn per unit (set after
    preparation with ``books.reprice``)."""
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
        iss = int(rng.integers(0, n_issuers))
        if f in ('gov', 'AA', 'A', 'BBB'):
            rating = 'GOV' if f == 'gov' else f
            out.append(bond('USD', RATING_ROLE[rating], eff, y, 0.04, zs if f == 'gov' else 0.0,
                            months=mo, rank=4 if f == 'gov' else 6,
                            issuer='UST' if f == 'gov' else f'{rating}{iss:03d}', rating=rating,
                            sector='GOV' if f == 'gov' else 'CORP'))
        elif f == 'FRN':
            out.append(frn(issue[2], max(1, rem // 12), float(rng.uniform(0.005, 0.015)), zs,
                           issuer=f'F{iss:03d}'))
            c = None
        elif f == 'ASW':
            out.append(asset_swap(issue[2], max(1, rem // 12), 0.04, zs, issuer=f'W{iss:03d}'))
        elif f == 'EURHEDGED':
            out.append(hedged_eur_bond(serial(2025, 1, 3), max(1, rem // 12), 0.04, zs, 1.08))
        elif f == 'IRS_USD':
            out.append(irs('USD', issue[2], max(1, rem // 12), 0.04, bool(rng.integers(0, 2)), 'CPTY2'))
        else:
            out.append(irs('EUR', serial(2025, 1, 3), max(1, rem // 12), 0.03, bool(rng.integers(0, 2)), 'CPTY3'))
        rates.append(c)
    return out, rates


def scaled_book(n, seed=20261202, conv=None, chunk=500, rem=(12, 361)):
    """Prepare the scaled book in chunks (BondPortfolio is called once per chunk) and set the
    drawn coupons."""
    cons, rates = scaled_contracts(n, seed, rem)
    conv = conv or conventions()
    parts = []
    for i in range(0, n, chunk):
        b = books.prepare(cons[i:i + chunk], conv)
        sched.save_cache()
        parts.append(books.reprice(b, rates[i:i + chunk]))
    return books.concat(parts)


# ------------------------------------------------------------------------------ shocks

def shock_list():
    """One list for assets and liabilities (Market's shock index): five key rates per currency
    (continuous, per currency: owner's decisions), parallel per currency, a spread shock per
    bucket, basis, FX, then the named combined stresses used by the margin buffer (rates, FX
    and spreads moving together; inputs of the mandate)."""
    out = [mkl.Shock('keyrate', 1e-4, key=j, ccy=c, label=f'kr{k:g}y.{c}')
           for c in CCYS for j, k in enumerate(mkl.KEY_TENORS)]
    out += [mkl.Shock('parallel', 1e-4, ccy=c, label=f'par.{c}') for c in CCYS]
    out += [mkl.Shock('spread', 1e-4, bucket=b, label=f'spread:{b}') for b, _ in SPREADS]
    out += [mkl.Shock('basis', 1e-4, label='basis'), mkl.Shock('fx', 0.01, ccy='EUR', label='fx:EUR')]
    return tuple(out)


def stresses():
    """Named combined stresses (rates, FX and spreads together), both directions."""
    up = mkl.Shock('composite', label='stress_up', parts=(
        mkl.Shock('parallel', 0.015, ccy='USD'), mkl.Shock('parallel', 0.010, ccy='EUR'),
        mkl.Shock('fx', -0.08, ccy='EUR'), mkl.Shock('spread', 0.005)))
    down = mkl.Shock('composite', label='stress_down', parts=(
        mkl.Shock('parallel', -0.015, ccy='USD'), mkl.Shock('parallel', -0.010, ccy='EUR'),
        mkl.Shock('fx', 0.08, ccy='EUR'), mkl.Shock('spread', 0.005)))
    return (up, down)


STRESS_PATH = mkl.Shock('composite', label='stress_path', parts=(
    mkl.Shock('parallel', -0.015, ccy='USD'), mkl.Shock('parallel', -0.010, ccy='EUR'),
    mkl.Shock('fx', 0.08, ccy='EUR'), mkl.Shock('spread', 0.005)))


STRESS_PATH_UP = mkl.Shock('composite', label='stress_path_up', parts=(
    mkl.Shock('parallel', 0.015, ccy='USD'), mkl.Shock('parallel', 0.010, ccy='EUR'),
    mkl.Shock('fx', -0.08, ccy='EUR'), mkl.Shock('spread', 0.005)))
