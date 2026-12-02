"""Build the ABS-2 modelx model.

    m = build_model(pool, template=None, sched=None, **behaviour)

Spaces (the model's Space tree; '<-' = derived from):

    Data            loan tape, revolving templates and purchase schedule (inputs)
    Behaviour       behavioural coefficients, choice of model and of method (inputs) -> rate inputs
    Mkt             market paths (the scenario set)
    Rates           one loan's behavioural rates as scalar Cells (base Space; user rates)
    Terms           deal terms (inputs)
    Waterfall       the deal in one view as scalar Cells (base Space)
    Path[s]         the pool and the deal on path s: loan projection, states at the valuation
     |              dates, purchases, pool rows, receipts, book()
     |- Deal          <- Waterfall: the deal on the path
     |- Rates[i]      <- Rates: rate Cells of loan i on the path (collect over all loans)
     |- Buy[c]        loans bought in month c
     |   `- Rates[t]  <- Rates (collect over the templates bought in month c)
     `- Date[d]       valuation date d: its six views, loans, waterfalls, values (collected over
         |            the dates before the clean-up call)
         |- View[x]     <- Waterfall: the deal in view x (released once valued)
         |- Rates[i]    <- Rates (collect over the loans live at the date)
         `- Buy[c]
             `- Rates[t] <- Rates
    Book            book(s): the tranches as FlowBook rows

Constants (grid, deal terms, coefficient indices) are model-level References.
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import flowbook                    # noqa: E402
import market                      # noqa: E402
import params as P                 # noqa: E402
from cells import (behaviour, buyrates, data, date, datebuyrates, daterates,   # noqa: E402
                   deal, mkt, path, pathrates, rates, view, waterfall)
from loanlib import api            # noqa: E402

NST = 3 + P.LAG                    # per-loan state: balance, rate, burnout, pending defaults

BEHAVIOUR = dict(P.PREPAY, **P.DEFAULT, **P.SEVERITY)
CHOICES = dict(prepay_model=0, default_model=0, method=0, chunk=256, threads=1,
               user_ramp=30, user_peak=0.08, user_decay=0.0001, user_floor=0.05,
               user_cdr_ramp=36, user_cdr_peak=0.004)


def _path_rates_outputs():
    return {'individual': {'smm': smm_row(0), 'mdr': mdr_row(), 'cum': cum_at()}}


def _date_rates_outputs():
    return {'individual': {'smm': np.stack([smm_row(x) for x in range(nv)]), 'mdr': mdr_row()}}


def _date_outputs():
    return {'individual': {'vk': vk()}}


def _book_flowbook(s):
    return Path[s].book()


def globals_():
    g = dict(np=np, math=math, api=api, market=market, flowbook=flowbook, nw=P.NW, lag=P.LAG,
             vdates=np.asarray(P.VDATES, dtype=np.int64), nst=NST, nq=P.N_DATES * NST,
             nv=P.N_VIEWS, n_kr=P.N_KR, n_shock=P.N_SHOCK, bp=P.BP, nage=P.NAGE,
             rows_names=api.ROWS)
    for order in (P.PREPAY_ORDER, P.DEFAULT_ORDER, P.SEVERITY_ORDER):
        for k, name in enumerate(order):
            g[name.upper()] = k
    return g


def data_refs(pool, template=None, sched=None):
    refs = {'t_' + k: np.ascontiguousarray(v) for k, v in pool.items()}
    if template is None:
        import pool as PL
        template = PL.revolving_template(4)
    refs.update({'u_' + k: np.ascontiguousarray(v) for k, v in template.items()})
    sched = sched or {}
    cs = [c for c in sorted(sched) for _ in sched[c]]
    ts = [t for c in sorted(sched) for t in sched[c]]
    refs['sched_c'] = np.asarray(cs, dtype=np.int64)
    refs['sched_t'] = np.asarray(ts, dtype=np.int64)
    refs['revolve'] = max(sched) if sched else 0
    return refs


def build_model(pool, template=None, sched=None, name='ABS2', **inputs):
    """pool: tape dict (pool.make_pool); template / sched: a revolving pool's purchase templates
    and schedule {c: template indices} (none: a static pool); inputs: Behaviour overrides."""
    import modelx as mx
    m = mx.new_model(name)
    for k, v in globals_().items():
        setattr(m, k, v)
    dt = m.new_space_from_module(data, name='Data', refs=data_refs(pool, template, sched))
    bh = m.new_space_from_module(behaviour, name='Behaviour',
                                 refs={**BEHAVIOUR, **CHOICES, **inputs})
    mk = m.new_space_from_module(mkt, name='Mkt', refs={'override': {}})
    lr = m.new_space_from_module(rates, name='Rates', refs={'B': bh})
    tm = m.new_space('Terms', refs={k: v for k, v in P.DEAL.items()})
    tm.doc = 'Deal terms (inputs): tranche shares, coupons, discount spreads, fee, reserve, OC, triggers, call.'
    wf = m.new_space_from_module(waterfall, name='Waterfall', refs={'Data': dt, 'T': tm})

    ps = m.new_space_from_module(path, name='Path', formula=lambda s: None,
                                 refs={'Data': dt, 'B': bh, 'Mkt': mk, 'T': tm,
                                       'date_filter': ()})
    de = ps.new_space('Deal', bases=wf)
    de.new_cells_from_module(deal)
    de.P = ps
    pr = ps.new_space('Rates', bases=lr, formula=lambda i: None)
    pr.new_cells_from_module(pathrates)
    pr.P, pr.Data = ps, dt
    pr.set_collect(over={'i': 'dom'}, outputs=_path_rates_outputs)
    by = ps.new_space('Buy', formula=lambda c: None)
    br = by.new_space('Rates', bases=lr, formula=lambda t: None)
    br.new_cells_from_module(buyrates)
    br.P, br.Data = ps, dt
    br.set_collect(over={'t': 'dom'}, outputs=_path_rates_outputs)

    ds = ps.new_space('Date', formula=lambda d: None)
    ds.new_cells_from_module(date)
    ds.P, ds.Data, ds.B, ds.T = ps, dt, bh, tm
    vw = ds.new_space('View', bases=wf, formula=lambda x: None)
    vw.new_cells_from_module(view)
    vw.D, vw.P = ds, ps
    dr = ds.new_space('Rates', bases=lr, formula=lambda i: None)
    dr.new_cells_from_module(daterates)
    dr.D, dr.Data = ds, dt
    dr.set_collect(over={'i': 'dom'}, outputs=_date_rates_outputs)
    db = ds.new_space('Buy', formula=lambda c: None)
    dbr = db.new_space('Rates', bases=lr, formula=lambda t: None)
    dbr.new_cells_from_module(datebuyrates)
    dbr.D, dbr.Data = ds, dt
    dbr.set_collect(over={'t': 'dom'}, outputs=_date_rates_outputs)
    ds.set_collect(over={'d': 'dom'}, outputs=_date_outputs)

    bk = m.new_space('Book')
    bk.Path = ps
    bk.new_cells('book', _book_flowbook)
    return m
