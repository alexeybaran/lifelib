"""Build the X-ABS modelx model for one loan representation.

    build_model(rep, pool, paths=(1,))     rep: 'a' scalar Cells via collect, 'b' vector Cells,
                                            'c' batch kernel

Spaces (all representations): Data (loan attributes), Views (view ids), Mkt (market rows by
view), Pool (pool rows by view, from the representation), WF[view] (waterfall, scalar Cells),
Val (values, risk, receipts, FlowBook). Representation (a) adds Loan[i, view] (collected over
i) and Hist; (b) adds Vec[view, dummy] (collected over dummy on (0,)) and VHist; (c) adds Kern.
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import absparams as P          # noqa: E402
import flowbook                # noqa: E402
import kerndrv                 # noqa: E402
import market                  # noqa: E402
import pool as pool_mod       # noqa: E402
from cells import (data, hist, kern, loan, loanv, mkt, newloan, poolv, newvec, nhist, nvhist, pool_a,  # noqa: E402
                   pool_b, pool_c, poolcommon, val, vec, vhist, views, wf)


def _loan_outputs():
    # keys from the view's close: the same for every item of one collect call (native), and
    # months before the valuation date are not emitted
    return {'sum': {'ni': {w: o_ni(w) for w in range(Views.vdate(view), nw)},
                    'pr': {w: o_pr(w) for w in range(Views.vdate(view), nw)},
                    'rc': {w: o_rc(w) for w in range(Views.vdate(view), nw)},
                    'bl': {w: o_bl(w) for w in range(Views.vdate(view), nw)},
                    'ls': {w: o_ls(w) for w in range(Views.vdate(view), nw)}},
            'individual': {'st': {q: o_st(q) for q in sq} if view % vpp == 0 else {}}}


def _loanv_outputs():
    return {'sum': {'ni': {q: o_ni(q) for q in qv},
                    'pr': {q: o_pr(q) for q in qv},
                    'rc': {q: o_rc(q) for q in qv},
                    'bl': {q: o_bl(q) for q in qv},
                    'ls': {q: o_ls(q) for q in qv}}}


def _vec_outputs():
    return {'individual': {'rows': rows(), 'st': states() if view % vpp == 0 else 0.0}}


def consts():
    return dict(
    lag=P.LAG, nw=P.NW, nstate=P.NSTATE, vpp=P.VIEWS_PER_PATH, vpd=P.VIEWS_PER_DATE,
    turnover=P.TURNOVER, ramp=P.RAMP, refi_max=P.REFI_MAX, refi_mid=P.REFI_MID,
    refi_slope=P.REFI_SLOPE, burn=P.BURN, cpr_cap=P.CPR_CAP, cdr_base=P.CDR_BASE,
    fico_ref=P.FICO_REF, fico_scale=P.FICO_SCALE, ltv_ref=P.LTV_REF, io_shock=P.IO_SHOCK,
    io_shock_m=P.IO_SHOCK_MONTHS, sev_a=P.SEV_A, sev_b=P.SEV_B, sev_min=P.SEV_MIN,
    sev_max=P.SEV_MAX)

WF_CONSTS = dict(
    lag=P.LAG, nw=P.NW, vpp=P.VIEWS_PER_PATH, n_tr=P.N_TR, tr_share=P.TR_SHARE,
    tr_float=P.TR_FLOAT, tr_coupon=P.TR_COUPON, tr_dspread=P.TR_DSPREAD,
    trustee_fee=P.TRUSTEE_FEE, reserve_pct=P.RESERVE_PCT, oc_target_pct=P.OC_TARGET_PCT,
    oc_step_pct=P.OC_STEP_PCT, oc_floor_pct=P.OC_FLOOR_PCT, stepdown=P.STEPDOWN,
    cumloss_limit=P.CUMLOSS_LIMIT, oc_trigger=P.OC_TRIGGER, call_pct=P.CALL_PCT)


def arrays(pool, prefix='a_'):
    return {prefix + k: np.ascontiguousarray(v) for k, v in pool.items()}


def vec_arrays(pool):
    n = len(pool['bal0'])
    return dict(arrays(pool), a_start=np.zeros(n, dtype=np.int64), a_coh=np.zeros(n, dtype=np.int64),
                a_add=np.zeros(n), ncoh=1)


def new_arrays(template, revolve, prefix):
    nl = pool_mod.new_loans(template, max(revolve, 1))
    out = arrays(nl, prefix)
    if prefix == 'a_':
        out['ncoh'] = max(revolve, 1)
    return out


def build_model(rep, pool, name=None, template=None, revolve=0, nested=0):
    """template: the revolving pool's purchase templates (pool.revolving_template); revolve:
    the number of purchase months (0: a static pool; the new-loan Spaces are still built);
    nested: 1 serves a date's conditional views by one loans -> views -> months pass (a, c)."""
    import modelx as mx
    model = mx.new_model(name or f'XABS_{rep}')
    if template is None:
        template = pool_mod.revolving_template(4)
    arr = arrays(pool)
    n = len(pool['bal0'])
    vdate_arr = np.asarray(P.VDATES, dtype=np.int64)
    d = model.new_space_from_module(data, name='Data', refs=dict(arr))
    vw = model.new_space_from_module(views, name='Views', refs={
        'vpp': P.VIEWS_PER_PATH, 'vpd': P.VIEWS_PER_DATE, 'vdate_arr': vdate_arr})
    mk = model.new_space_from_module(mkt, name='Mkt', refs={'market': market, 'vpp': P.VIEWS_PER_PATH})
    common = dict(consts(), Data=d, Views=vw, Mkt=mk, math=math, np=np, vdate_arr=vdate_arr)
    pl = model.new_space_from_module(poolcommon, name='Pool', refs={
        'np': np, 'nw': P.NW, 'vpp': P.VIEWS_PER_PATH, 'Views': vw, 'revolve': revolve,
        'nested': nested})
    if rep == 'a':
        ln = model.new_space_from_module(loan, name='Loan', formula=lambda i, view: None,
                                         refs=dict(common, ids=tuple(range(n)),
                                                   months=tuple(range(P.NW)),
                                                   sq=tuple(range(P.N_DATES * P.NSTATE))))
        hs = model.new_space_from_module(hist, name='Hist', refs={'Loan': ln, 'np': np, 'nstate': P.NSTATE,
                                                                   'vpp': P.VIEWS_PER_PATH})
        ln.Hist = hs
        ln.set_collect(over={'i': 'ids'}, outputs=_loan_outputs)
        td = model.new_space_from_module(data, name='TData', refs=arrays(template))
        nln = model.new_space('NewLoan', bases=ln, formula=lambda i, c, view: None,
                              refs={'TData': td, 'tids': tuple(range(len(template['bal0'])))})
        nln.new_cells_from_module(newloan)
        nh = model.new_space_from_module(nhist, name='NHist', refs={'NewLoan': nln, 'np': np, 'nstate': P.NSTATE,
                                                                     'vpp': P.VIEWS_PER_PATH})
        nln.NHist = nh
        nln.set_collect(over={'i': 'tids'}, outputs=_loan_outputs)
        lv = model.new_space_from_module(loanv, name='LoanV', formula=lambda i, s, d: None,
                                         refs=dict(common, Hist=hs, ids=tuple(range(n)),
                                                   qv=tuple(range(P.VIEWS_PER_DATE * P.NW))))
        lv.set_collect(over={'i': 'ids'}, outputs=_loanv_outputs)
        pl.LoanV = lv
        pl.new_cells_from_module(poolv)
        pl.Loan = ln
        pl.Hist = hs
        pl.NewLoan = nln
        pl.NHist = nh
        pl.new_cells_from_module(pool_a)
    elif rep == 'b':
        vc = model.new_space_from_module(vec, name='Vec', formula=lambda view, dummy: None,
                                         refs=dict(common, **vec_arrays(pool), one=(0,)))
        vh = model.new_space_from_module(vhist, name='VHist', refs={'Vec': vc, 'vpp': P.VIEWS_PER_PATH})
        vc.VHist = vh
        vc.set_collect(over={'dummy': 'one'}, outputs=_vec_outputs)
        nv = model.new_space('NewVec', bases=vc, formula=lambda view, dummy: None,
                             refs=new_arrays(template, revolve, 'a_'))
        nv.new_cells_from_module(newvec)
        nvh = model.new_space_from_module(nvhist, name='NVHist', refs={'NewVec': nv, 'vpp': P.VIEWS_PER_PATH})
        nv.VHist = nvh
        nv.set_collect(over={'dummy': 'one'}, outputs=_vec_outputs)
        pl.Vec = vc
        pl.VHist = vh
        pl.NewVec = nv
        pl.NVHist = nvh
        pl.new_cells_from_module(pool_b)
    elif rep == 'c':
        import loankernel
        kn = model.new_space_from_module(kern, name='Kern', refs=dict(
            arr, **new_arrays(template, revolve, 'n_'), Views=vw, Mkt=mk, kerndrv=kerndrv,
            loankernel=loankernel, pool_mod=pool_mod, vpp=P.VIEWS_PER_PATH, vdate_arr=vdate_arr,
            revolve=revolve, np=np, prm=kerndrv.params()))
        pl.Kern = kn
        pl.new_cells_from_module(pool_c)
    else:
        raise ValueError(rep)
    w = model.new_space_from_module(wf, name='WF', formula=lambda view: None, refs=dict(
        WF_CONSTS, Pool=pl, Mkt=mk, Views=vw, math=math, pool_bal0=float(pool['bal0'].sum()),
        revolve=revolve))
    w.WF = w
    model.new_space_from_module(val, name='Val', refs=dict(
        WF=w, Views=vw, np=np, flowbook_mod=flowbook, n_tr=P.N_TR, n_kr=P.N_KR,
        n_shock=P.N_SHOCK, bp=P.BP, vpp=P.VIEWS_PER_PATH, nw=P.NW, tr_share=P.TR_SHARE,
        tr_names=P.TR_NAMES, pool_bal0=float(pool['bal0'].sum()), vdate_arr=vdate_arr))
    return model


def set_pool(model, pool, rep, template=None, revolve=0, nested=0):
    """Bind another pool (and revolving set-up) on a fresh exported/compiled instance."""
    if template is None:
        template = pool_mod.revolving_template(4)
    for k, v in arrays(pool).items():
        setattr(model.Data, k, v)
    if rep == 'a':
        model.Loan.ids = tuple(range(len(pool['bal0'])))
        model.LoanV.ids = tuple(range(len(pool['bal0'])))
        for k, v in arrays(template).items():
            setattr(model.TData, k, v)
        model.NewLoan.tids = tuple(range(len(template['bal0'])))
    elif rep == 'b':
        for k, v in vec_arrays(pool).items():
            setattr(model.Vec, k, v)
        for k, v in new_arrays(template, revolve, 'a_').items():
            setattr(model.NewVec, k, v)
    else:
        for k, v in dict(arrays(pool), **new_arrays(template, revolve, 'n_')).items():
            setattr(model.Kern, k, v)
        model.Kern.revolve = revolve
    P0 = float(pool['bal0'].sum())
    model.WF.pool_bal0 = P0
    model.Val.pool_bal0 = P0
    model.WF.revolve = revolve
    model.Pool.revolve = revolve
    model.Pool.nested = nested
