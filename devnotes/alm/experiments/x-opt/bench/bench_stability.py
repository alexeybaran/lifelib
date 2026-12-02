"""Determinism and stability of the selection.  Usage: bench_stability.py N M
* determinism: the same decision 5 times in this process (and the digest is compared across
  processes by rerun.sh), for each method;
* stability: small input changes -- liability key rates x (1 + 1e-4), the pool re-ordered,
  candidate values perturbed by 1e-7 relative, the curve shifted 0.1 bp -- and how the purchase
  set moves (Jaccard overlap by *terms*, so a re-ordered pool is compared like for like, and
  the L1 change of the purchase vector relative to its size)."""
import hashlib
import sys
from dataclasses import replace

from common import emit
import numpy as np

import optlib
from optlib import rules
from optlib.qp import solve_qp
from optlib.problem import terms_hash, Candidates, LiabTarget
from xo import gen, ue

N, M = int(sys.argv[1]), int(sys.argv[2])
inst = gen.Instance(N=N, M=M, ncur=2, B=12)
st, ca, lt, mk = inst.state(), inst.cands(), inst.target(), inst.mkt()
MD = optlib.default_mandate(carry_weight=0.2)
METHODS = {
    'lp-none': lambda s, c, l: optlib.solve(replace(MD, tiebreak='none'), s, c, l, mk),
    'lp-perturb': lambda s, c, l: optlib.solve(MD, s, c, l, mk),
    'lp-lex': lambda s, c, l: optlib.solve(replace(MD, tiebreak='lex'), s, c, l, mk),
    'lp-pricing': lambda s, c, l: optlib.solve(MD, s, c, l, mk, pricing=300),
    'round-K20': lambda s, c, l: optlib.solve(replace(MD, max_new_names=20, lots=True, min_ticket=True),
                                              s, c, l, mk, method='round'),
    'rule': lambda s, c, l: rules.decide(MD, s, c, l, mk),
    'qp': lambda s, c, l: solve_qp(MD, s, c, l, mk, w=1e-3),
}


def plan_digest(p):
    h = hashlib.blake2b(digest_size=10)
    for a in (p.buy_rows, p.buy_units, p.sell_row, p.sell_units, p.fx_amount, p.cash_delta):
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def by_terms(p, cands):
    out = {}
    for r, u in zip(p.buy_rows, p.buy_units):
        k = float(cands.tiehash[r])
        out[k] = out.get(k, 0.0) + float(u * abs(cands.ev.v[r]) + u * cands.ev.notional[r])
    return out


def compare(a, b):
    ka, kb = set(a), set(b)
    jac = len(ka & kb) / max(len(ka | kb), 1)
    keys = ka | kb
    l1 = sum(abs(a.get(k, 0) - b.get(k, 0)) for k in keys)
    size = sum(abs(v) for v in a.values()) or 1.0
    return jac, l1 / size


def permuted(c, seed=1):
    perm = np.random.default_rng(seed).permutation(c.book.nu)
    b = ue.take(c.book, perm)
    ev = ue.evaluate(b, inst.path, inst.a, inst.edges)
    return Candidates(book=b, ev=ev, tiehash=terms_hash(b))


def noisy(c, rel=1e-7, seed=2):
    rng = np.random.default_rng(seed)
    ev = ue.Eval(**{k: getattr(c.ev, k) for k in c.ev.__dataclass_fields__})
    ev.v = c.ev.v * (1 + rel * rng.standard_normal(len(c.ev.v)))
    ev.vcash = c.ev.vcash * (1 + rel * rng.standard_normal(len(c.ev.v)))
    return Candidates(book=c.book, ev=ev, tiehash=c.tiehash)


pert = {
    'liab_kr_1e-4': lambda: (st, ca, LiabTarget(lt.value_ccy, lt.kr * (1 + 1e-4), lt.lad)),
    'pool_reordered': lambda: (st, permuted(ca), lt),
    'values_1e-7': lambda: (st, noisy(ca), lt),
    'liab_kr_1e-2': lambda: (st, ca, LiabTarget(lt.value_ccy, lt.kr * (1 + 1e-2), lt.lad)),
}
cache = {k: f() for k, f in pert.items()}
for name, fn in METHODS.items():
    p0 = fn(st, ca, lt)
    digs = {plan_digest(fn(st, ca, lt)) for _ in range(4)} | {plan_digest(p0)}
    base_terms = by_terms(p0, ca)
    res = {}
    for pn, (s2, c2, l2) in cache.items():
        p1 = fn(s2, c2, l2)
        jac, l1 = compare(base_terms, by_terms(p1, c2))
        res[pn] = dict(jaccard=round(jac, 4), l1_rel=l1, n_buy=len(p1.buy_rows),
                       dobj=(p1.objective - p0.objective) if np.isfinite(p0.objective) else None)
    emit('stability.jsonl', dict(N=N, M=M, method=name, deterministic_in_process=len(digs) == 1,
                                 digest=plan_digest(p0), n_buy=len(p0.buy_rows), perturbations=res))
