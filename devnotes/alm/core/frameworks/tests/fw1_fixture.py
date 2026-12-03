"""Small FW-1 fixtures with known answers (shared by tests and benches).

* ``matched``: zero-coupon government bonds maturing in the month of each payment of a
  run-off annuity, notional = the payment (no reinvestment risk, no D&D: rating GOV) -- the
  BEL on every path is the market value of that book (``matched_mv``), and the closed form
  sum_i N_i P(0, T_i) on the bonds' discount curve (``matched_closed_form``);
* ``short``: one zero-coupon bond maturing at month 35 backing a 96-month annuity: the cash
  is reinvested at the paths' rates -- the falling-rate paths need more;
* ``long``: one 30-year zero-coupon bond backing a 60-month annuity: it is sold to pay -- the
  rising-rate paths need more.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CORE = HERE.parents[1]
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))
import almcore_path  # noqa: E402
almcore_path.setup()

from almcore.assetlib import books  # noqa: E402
from model import universe as U  # noqa: E402
from frameworks.bermuda import assumptions as A, model as FM  # noqa: E402


def zcb(year, month, day=28, label=''):
    return dict(type='BOND', ccy='USD', disc='USD.OIS', tenor='6M', dc='Thirty360.BondBasis',
                coupon=0.0, zs=0.0, effective=U.serial(2024, 6, 28),
                termination=U.serial(year, month, day), liq_rank=4, issuer='UST', rating='GOV',
                sector='GOV', par=('pvc', 1.0), label=label or f'zcb {year}-{month}', **U.USD_KW)


def month_ymd(i):
    """(year, month) of model month i (node i + 1 is the end of that calendar month)."""
    y, m = divmod(i, 12)
    return 2025 + y, m + 1


CASES = {
    # name: (T, annuity, bond months)
    'matched': (72, dict(amount=1000.0, decay=0.01, term=60), None),
    'short': (108, dict(amount=1000.0, decay=0.0, term=96), (35,)),
    'long': (72, dict(amount=1000.0, decay=0.0, term=60), (359,)),
}


def case_book(name):
    T, ann, months = CASES[name]
    if months is None:          # matched: one bond per payment, notional = payment
        months = tuple(range(ann['term']))
        w = np.array([ann['amount'] * (1.0 - ann['decay']) ** t for t in months])
    else:
        w = np.ones(len(months))
    book = books.prepare([zcb(*month_ymd(i), label=f'zcb m{i}') for i in months],
                         U.conventions())
    return T, ann, book, w


def configs(control='scale', inner=('rule',), haircuts=False, **kw):
    hc = A.dd_haircuts() if haircuts else None
    return tuple(A.TrialConfig(name=f'{k}/{control}', control=control,
                               strategy=A.inner_strategy(k), haircuts=hc, **kw) for k in inner)


def build(name, *, configs_=None, xtol=1e-4, model_name=None, **kw):
    T, ann, book, w = case_book(name)
    return FM.build_model(T, configs=configs_ if configs_ is not None else configs(),
                          xtol=xtol, opening_book=book, opening_weights=w,
                          templates=U.template_books(T, n_issuers=1), liabilities='annuity',
                          annuity=ann, model_name=model_name or f'FW1{name}', **kw)


def matched_mv(m, s=FM.FIRST_ID):
    """Market value of the matched book at the opening (the core's valuation)."""
    P = m.Path[s]
    return float(np.asarray(m.Universe.opening_weights) @ P.opening_val(-1).pv)


def matched_closed_form(m, s=FM.FIRST_ID):
    """sum_i N_i P(0, T_i) on the bonds' curve, from the market context's discount factors
    (independent of the leg kernel): the flows' dates and amounts read off the book."""
    P = m.Path[s]
    ctx = P.ctx(-1)
    c = m.Scenarios.set_info().role_index['USD.OIS']
    book = m.Universe.opening_book
    a = book.a
    w = np.asarray(m.Universe.opening_weights)
    as_of = U.node_date(0)
    tot = 0.0
    for p in range(book.npkg):
        for leg in book.pk_leg[book.pk_lo[p]:book.pk_lo[p + 1]]:
            for f in range(a['cf_lo'][leg], a['cf_lo'][leg + 1]):
                d = int(a['cf_date'][f]) - int(as_of)
                if d > 0:
                    tot += w[p] * float(a['cf_amount'][f]) * ctx.df_day(c, d)
    return tot
