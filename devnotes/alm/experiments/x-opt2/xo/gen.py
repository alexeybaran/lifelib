"""Instances for the decision benchmarks: a held book of N units, a pool of M units, cash,
liabilities, at a decision date.  Deterministic in (seed, sizes)."""
import numpy as np

from almopt.state import Holdings, Candidates, DecisionMarket
from almopt.state import terms_hash
from . import market, ue, liab as liabmod


def edges_for(B):
    """Bucket edges in months: 12 annual buckets, or 24 = monthly-quarterly first year +
    annual after (B=24: 4 quarterly, then 20 annual)."""
    if B <= 12:
        return np.arange(12, 12 * B + 1, 12)
    q = np.array([3, 6, 9, 12])
    return np.concatenate([q, 12 + 12 * np.arange(1, B - 3)])


def pool_size_parts(M, ncur):
    ns = 2 if M >= 1000 else 1
    tenors = (2, 3, 5, 7, 10, 15, 20, 25, 30) if M >= 1000 else (2, 5, 10, 20, 30)
    nd = len(tenors) * ncur * 2 * ns + (2 if ncur > 1 else 0)
    n_asw = M // 100
    return dict(n_bonds=max(M - nd - n_asw, 10), swap_tenors=tenors, netting_sets=ns, n_asw=n_asw)


def pool(uni, path, a, M, seed=0):
    p = pool_size_parts(M, path.ncur)
    return ue.make_pool(uni, path, a, p['n_bonds'], swap_tenors=p['swap_tenors'], n_asw=p['n_asw'],
                        netting_sets=p['netting_sets'], seed=seed)


def evaluate_pool(book, path, a, edges):
    ev = ue.evaluate(book, path, a, edges)
    return Candidates(book=book, ev=ev, tiehash=terms_hash(book))


def holdings_from(books, qs, path, a, edges, cash, enc=None):
    """Holdings over a list of cohort books (cohort id = list position or given ids)."""
    evs, attrs, coh, row, q = [], [], [], [], []
    for cid, (b, qq) in books_items(books, qs):
        live = b.u_last >= a
        idx = np.nonzero(live & (qq != 0))[0]
        if not len(idx):
            continue
        e = ue.evaluate(b, path, a, edges)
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


def books_items(books, qs):
    if isinstance(books, dict):
        return [(k, (books[k], qs[k])) for k in sorted(books)]
    return list(enumerate(zip(books, qs)))


class Instance:
    """A decision at as-of month 0: opening book of N units scaled to (1 + surplus) x
    liabilities, cash share, pool of M units, B ladder buckets, ncur currencies."""

    def __init__(self, N, M, ncur=2, B=12, seed=0, surplus=0.08, cash_share=0.06, n_swaps=40,
                 a=0):
        self.path = market.Path(ncur, seed=7 + seed)
        self.uni = ue.Universe(ncur, seed=11 + seed)
        self.edges = edges_for(B)
        self.liab = liabmod.make(self.path)
        self.a = a
        ob, w = ue.make_opening(self.uni, self.path, N, seed=3 + seed, n_swaps=n_swaps)
        e0 = ue.evaluate(ob, self.path, 0, self.edges, need=('v',))
        lv = float(self.liab.target(0, self.edges).value_ccy.sum())
        total = (1 + surplus) * lv
        inv = float(w[~ob.u_deriv] @ (e0.vcash * self.path.fx[0, ob.u_ccy])[~ob.u_deriv])
        k = total * (1 - cash_share) / inv
        w = w.copy()
        w[~ob.u_deriv] *= k
        w[ob.u_deriv] *= total / 200.0
        self.open_book, self.open_q = ob, w
        C = ncur
        sh = np.array([0.7, 0.3])[:C]; sh = sh / sh.sum()
        self.cash = total * cash_share * sh / self.path.fx[0, :C]
        self.M, self.N, self.seed = M, N, seed

    def mkt(self):
        return DecisionMarket(as_of=self.a, fx=self.path.fx[self.a, :self.path.ncur].copy())

    def state(self):
        return holdings_from([self.open_book], [self.open_q], self.path, self.a, self.edges,
                             self.cash)

    def cands(self, seed=None):
        b = pool(self.uni, self.path, self.a, self.M, seed=self.seed if seed is None else seed)
        return evaluate_pool(b, self.path, self.a, self.edges)

    def target(self):
        return self.liab.target(self.a, self.edges)
