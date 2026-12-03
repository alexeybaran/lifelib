"""The core model with the ABS model as its supplier of rows (ABS-3).

    m = build_model(deals=make_deals(T, ...), abs_params=None, **core_kwargs)

The core is built unchanged (``model.build.build_model``); its toy supplier ``Path.Supplier``
is removed and the ABS model is built in its place, under the same name and with the same
three Cells the portfolio calls (``opening_rows``, ``candidates``, ``flowbook``).  Nothing in
the portfolio, the strategies or the decisions knows that the rows are ABS tranches.

Space tree added (everything per path is a child of ``Path``, released with the path item):

    AbsTerms               deal terms (References)
    AbsWaterfall           the waterfall as scalar Cells (base Space; cells_waterfall)
    Path[s].Supplier       the hand-off and what deals share on the path (cells_supplier)
     `- Deal[i]            one deal (collect over the deals; released after its tables)
         |- Wf             <- AbsWaterfall: the deal on the realised path
         `- Node[a]        the deal as of its month a (collect over its nodes)
             `- View[x]    <- AbsWaterfall: the deal in view x (released once read)
"""
import math

import numpy as np

from almcore import assetlib
from loanlib import api
from model import build as core_build, universe as U

from abslib import market as amk, params as AP, pool as apool, tranches as atr
from . import cells_deal, cells_node, cells_supplier, cells_view, cells_waterfall

RATE_LABELS = tuple(f'kr{k}y.USD' for k in (2, 5, 10, 20, 30)) + ('par.USD',)
SPREAD_LABELS = ('spread:AA.CORP', 'spread:A.CORP', 'spread:BBB.CORP')


def make_deals(T, opening=((-1, 400, 11, (1.0, 1.0, 0.99, 0.97)),), offers=(), n_new=200,
               seed_base=5000, tapes=None):
    """Static deal specs {id: spec}: opening deals (id < 0, cut-off at node 0; (id, loans,
    seed, price per tranche)), and a new deal issued at node dm + 1 for each offer month dm
    (id dm; ``n_new`` loans; priced at par).  ``tapes`` {id: tape} replaces a generated tape."""
    out = {}
    for i, n, seed, price in opening:
        out[int(i)] = dict(kind='opening', N0=0, n=int(n), seed=int(seed), price=tuple(price),
                           tape=(tapes or {}).get(i))
    for dm in offers:
        if dm + 1 <= T:
            out[int(dm)] = dict(kind='new', N0=int(dm) + 1, n=int(n_new),
                                seed=int(seed_base + dm), price=(1.0, 1.0, 1.0, 1.0),
                                tape=(tapes or {}).get(dm))
    return out


def risk_nodes_of(specs, T):
    """Nodes at which any run decides (close t, node t + 1): K is supplied there."""
    out = {0}
    for sp in specs.values():
        for t in range(T):
            if sp.is_decision(t):
                out.add(t + 1)
    return tuple(sorted(out))


def abs_params(T, specs, **kw):
    p = dict(market=dict(AP.MARKET), tranche=dict(AP.TRANCHE), spread_mode='bucket',
             coefs=AP.coefs(), rate_labels=RATE_LABELS, spread_labels=SPREAD_LABELS,
             new_fixed_margin=dict(AP.NEW_ISSUE_FIXED_MARGIN), threads=1,
             risk_nodes=risk_nodes_of(specs, T))
    for k, v in kw.items():
        if k == 'behaviour':
            p['coefs'] = AP.coefs(**v)
        else:
            p[k] = v
    p['risk_nodes'] = tuple(sorted(set(p['risk_nodes'])))
    return p


def _deal_outputs():
    V, E, K, L = tables()
    return {'individual': {'R': R(), 'V': V, 'E': E, 'K': K, 'L': L, 'zs': zs(), 'coupons': coupons()}}


def _node_outputs():
    return {'individual': out()}


def _key_i(i):
    return None


def _key_a(a):
    return None


def _key_x(x):
    return None


def _override(space, module, prefix):
    for n in dir(module):
        f = getattr(module, n)
        if n.startswith(prefix) and callable(f) and getattr(f, '__module__', '') == module.__name__:
            name = n[len(prefix):]
            if name in space.cells:
                space.cells[name].formula = f
            else:
                space.new_cells(name, f)


def build_model(*, deals=None, abs_params_=None, terms=None, **core_kw):
    """The core model (``core_kw`` as ``model.build.build_model``) with the ABS supplier;
    ``terms`` replaces entries of the deal terms (``abslib.params.DEAL``); the tranche ratings
    (``abs_params_['tranche']['rating']``) must name one rating per tranche."""
    T = int(core_kw.get('horizon', 120))
    specs = core_kw.get('specs') or core_build.default_specs(T)
    core_kw['specs'] = specs
    m = core_build.build_model(**core_kw)
    path = m.Path
    del path.Supplier
    absp = abs_params_ if abs_params_ is not None else abs_params(T, specs)
    deals = deals if deals is not None else make_deals(T)

    terms_sp = m.new_space('AbsTerms')
    for k, v in dict(AP.DEAL, **(terms or {})).items():
        setattr(terms_sp, k, v)
    if len(absp['tranche']['rating']) != len(terms_sp.tr_share):
        raise ValueError('one tranche rating per tranche of the terms')
    wf = m.new_space_from_module(cells_waterfall, name='AbsWaterfall')
    for k, v in dict(T=terms_sp, nw=AP.NW, lag=AP.LAG, math=math).items():
        setattr(wf, k, v)

    common = dict(Market=path.Market, Scenarios=m.Scenarios, assetlib=assetlib, amk=amk,
                  atr=atr, apool=apool, api=api, np=np, math=math, T=terms_sp, absp=absp,
                  deals=deals, horizon=T, n_nodes=T + 1, conv=U.conventions(), nw=AP.NW,
                  lag=AP.LAG)
    sup = path.new_space('Supplier')
    deal = sup.new_space('Deal', formula=_key_i)
    node = deal.new_space('Node', formula=_key_a)
    for sp in (sup, deal, node):
        for k, v in common.items():
            setattr(sp, k, v)
    core_build._add(sup, cells_supplier)
    core_build._add(deal, cells_deal)
    core_build._add(node, cells_node)
    deal.S = sup
    node.S, node.D = sup, deal

    dwf = deal.new_space('Wf', bases=wf)
    _override(dwf, cells_view, 'wf_')
    dwf.D = deal
    view = node.new_space('View', bases=wf, formula=_key_x)
    _override(view, cells_view, 'view_')
    view.N, view.D = node, deal

    node.set_collect(over={'a': 'dom'}, outputs=_node_outputs)
    deal.set_collect(over={'i': 'dom'}, outputs=_deal_outputs)
    calibrate_opening(m)
    return m


def calibrate_opening(m, base=0):
    """The opening deals' z-spreads, calibrated once on the base path's market at node 0 (path
    ``base``: the deterministic path) and carried as deal data (``spec['zs']``) to every path:
    a path stressed from node 0 values the opening tranches off their price instead of
    re-calibrating them to it.  New issues are priced on their own path at their issue."""
    sup = m.Path.Supplier
    deals = sup.deals
    todo = [i for i in sorted(deals) if deals[i]['N0'] == 0 and deals[i].get('zs') is None]
    if not todo:
        return
    zs = {i: tuple(float(z) for z in m.Path[base].Supplier.Deal[i].zs()) for i in todo}
    del m.Path[base]
    new = {i: (dict(s, zs=zs[i]) if i in zs else s) for i, s in deals.items()}
    for sp in (sup, sup.Deal, sup.Deal.Node):
        sp.deals = new
