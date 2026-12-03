"""The fast decision pipeline (X-OPT2 part B).

    prepared = prepare_pool(uni, path, a, M, seed)        # per path, ahead of the run: terms only
    cands    = evaluate_pool(prepared, path, a, edges)    # compiled kernel, no flow table
    state    = holdings(books, qs, path, a, edges, cash)  # compiled kernel over held flows
    plan     = xmandate.decide(mandate, state, cands, liab, mkt, pricing=300)
    cohort   = pool.to_book(prepared.tb, plan.buy_rows)   # flows for the bought rows only
"""
from dataclasses import dataclass

import numpy as np

from xo import ue
from . import fastev, pool
from .state import Candidates, Holdings, DecisionMarket  # noqa: F401 (re-exported)


@dataclass(frozen=True, eq=False)
class Prepared:
    tb: pool.TermBook
    tiehash: np.ndarray
    a: int


def prepare_pool(uni, path, a, M, seed=0):
    tb = pool.make_pool(uni, path, a, M, seed=seed)
    return Prepared(tb=tb, tiehash=pool.terms_hash(tb), a=a)


def evaluate_pool(prep, path, a, edges):
    return Candidates(book=prep.tb, ev=fastev.eval_terms(prep.tb, path, a, edges),
                      tiehash=prep.tiehash)


def holdings(books, qs, path, a, edges, cash, enc=None):
    """Holdings over cohort books {cohort id: ue.Book} with units {id: q} (compiled kernel)."""
    items = [(k, books[k], qs[k]) for k in sorted(books)] if isinstance(books, dict) else \
        [(i, b, q) for i, (b, q) in enumerate(zip(books, qs))]
    evs, attrs, coh, row, q = [], [], [], [], []
    for cid, b, qq in items:
        idx = np.nonzero((b.u_last >= a) & (qq != 0))[0]
        if not len(idx):
            continue
        e = fastev.eval_book(b, path, a, edges)
        evs.append((e, idx))
        coh.append(np.full(len(idx), cid)); row.append(idx); q.append(qq[idx])
        attrs.append(dict(issuer=b.u_issuer[idx], rating=b.u_rating[idx], sector=b.u_sector[idx],
                          ccy=b.u_ccy[idx], deriv=b.u_deriv[idx], netting=b.u_netting[idx],
                          kind=b.u_kind[idx], last=b.u_last[idx]))
    ev = ue.Eval(**{k: np.concatenate([getattr(e, k)[i] for e, i in evs])
                    for k in ('v', 'vcash', 'vccy', 'kr', 'krd', 'lad', 'carry', 'vd',
                              'notional', 'cost', 'live')}, flows=sum(e.flows for e, _ in evs))
    at = {k: np.concatenate([d[k] for d in attrs]) for k in attrs[0]}
    q = np.concatenate(q)
    free = np.abs(q) if enc is None else np.maximum(np.abs(q) - enc, 0)
    return Holdings(cohort=np.concatenate(coh), row=np.concatenate(row), q=q, free=free, ev=ev,
                    attrs=at, cash=np.asarray(cash, float))


class Instance:
    """X-OPT's decision instance (xo.gen.Instance: opening book of N units scaled to 1.08 x
    liabilities, 6% cash, two currencies), with one issuer universe large enough for M distinct
    bonds (200 issuers up to M = 10,000, as in x-opt) and pools as term books."""

    def __init__(self, N, M, ncur=2, B=12, seed=0, surplus=0.08, cash_share=0.06, n_swaps=40,
                 a=0):
        from xo import gen, market, liab as liabmod
        self.path = market.Path(ncur, seed=7 + seed)
        self.uni = pool.universe_for(ncur, M, seed=11 + seed)
        self.edges = gen.edges_for(B)
        self.liab = liabmod.make(self.path)
        self.a = a
        ob, w = ue.make_opening(self.uni, self.path, N, seed=3 + seed, n_swaps=n_swaps)
        e0 = ue.evaluate(ob, self.path, 0, self.edges, need=('v',))
        lv = float(self.liab.target(0, self.edges).value_ccy.sum())
        total = (1 + surplus) * lv
        inv = float(w[~ob.u_deriv] @ (e0.vcash * self.path.fx[0, ob.u_ccy])[~ob.u_deriv])
        w = w.copy()
        w[~ob.u_deriv] *= total * (1 - cash_share) / inv
        w[ob.u_deriv] *= total / 200.0
        self.open_book, self.open_q = ob, w
        sh = np.array([0.7, 0.3])[:ncur]
        self.cash = total * cash_share * (sh / sh.sum()) / self.path.fx[0, :ncur]
        self.N, self.M, self.seed = N, M, seed

    def prepare(self, seed=None):
        return prepare_pool(self.uni, self.path, self.a, self.M,
                            seed=self.seed if seed is None else seed)

    def state(self):
        return holdings([self.open_book], [self.open_q], self.path, self.a, self.edges, self.cash)

    def target(self):
        return self.liab.target(self.a, self.edges)

    def mkt(self):
        from .state import DecisionMarket
        return DecisionMarket(as_of=self.a, fx=self.path.fx[self.a, :self.path.ncur].copy())
