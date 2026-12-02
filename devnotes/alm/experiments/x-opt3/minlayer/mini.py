"""mini -- the smallest own mandate layer that meets R1-R7.

An expression is ``R`` rows of ``sum_b T_b @ x_b + const`` with one scipy sparse matrix per
variable block and optional row labels.  Algebra (``+ - * @ sum take sel``) is sparse matrix
algebra; labels are checked, never aligned silently: two labelled operands must carry the same
labels in the same order (``sum(by=, keys=)`` and ``sel`` put rows in a stated order), an
unlabelled operand of the same length combines by position (numpy semantics).  Row groups are
named; every report (duals, binding rows, soft use, infeasibility, plan check) is by
``name[label]``.  Solver: HiGHS (dual simplex, no presolve, one thread: deterministic).
"""
import numpy as np
import highspy
import scipy.sparse as sp

INF = np.inf
OPTS = dict(solver='simplex', presolve='off', threads=1, random_seed=0, output_flag=False)


class Expr:
    __array_ufunc__ = None                                  # numpy defers: a @ x, w * x

    def __init__(self, terms, const, labels=None):
        self.terms, self.const = terms, np.asarray(const, float)   # {Var: csr [R x n]}, [R]
        self.labels = None if labels is None else list(labels)

    R = property(lambda s: len(s.const))

    def _lab(self, o):
        if self.labels is not None and o.labels is not None and self.labels != o.labels:
            raise ValueError(f'row labels differ ({self.labels[:4]}... vs {o.labels[:4]}...):'
                             ' state the order with sum(by=, keys=) or sel()')
        return self.labels if self.labels is not None else o.labels

    def __add__(self, o):
        if not isinstance(o, Expr):
            return Expr(self.terms, self.const + o, self.labels)
        if o.R != self.R:                                   # a one-row operand is broadcast
            if o.R == 1:
                o = o.take(np.zeros(self.R, int))
            elif self.R == 1:
                return o + self
            else:
                raise ValueError(f'{self.R} rows + {o.R} rows')
        t = dict(self.terms)
        for v, m in o.terms.items():
            t[v] = t[v] + m if v in t else m
        return Expr(t, self.const + o.const, self._lab(o))

    __radd__ = __add__
    __neg__ = lambda s: s * -1.0
    __sub__ = lambda s, o: s + (-o)
    __rsub__ = lambda s, o: (-s) + o

    def __mul__(self, w):                                   # number or one weight per row
        w = np.asarray(w, float)
        D = w if w.ndim == 0 else sp.diags(np.broadcast_to(w, (self.R,)))
        return Expr({v: (D * m if w.ndim == 0 else D @ m).tocsr() for v, m in self.terms.items()},
                    self.const * w, self.labels)

    __rmul__ = __mul__

    def map(self, X, labels=None):
        """X @ self: new rows as linear combinations of these (X: [k x R], dense or sparse)."""
        Xs = sp.csr_matrix(X)
        return Expr({v: Xs if m is v.eye else (Xs @ m).tocsr() for v, m in self.terms.items()},
                    Xs @ self.const, labels)

    __rmatmul__ = map

    def sum(self, by=None, keys=None, names=None):
        """Total, or grouped by ``by`` (a code per row): rows ``keys`` (default: the sorted
        codes present) in that order; codes outside ``keys`` drop out."""
        if by is None:
            return self.map(np.ones((1, self.R)), labels=None)
        by = np.asarray(by)
        keys = list(np.unique(by)) if keys is None else list(keys)
        ks = np.asarray(keys)
        o = np.argsort(ks, kind='stable')
        j = np.minimum(np.searchsorted(ks[o], by), len(ks) - 1)
        i = np.nonzero(ks[o][j] == by)[0]                   # rows whose code is a key
        r = o[j]
        G = sp.csr_matrix((np.ones(len(i)), (r[i], i)), shape=(len(keys), self.R))
        return self.map(G, [names(k) if names else k for k in keys])

    def take(self, idx, weight=None, labels=None):
        """Rows idx (repeats allowed), times weight: e.g. a group's sale onto its holdings."""
        idx = np.asarray(idx, int)
        w = np.ones(len(idx)) if weight is None else np.broadcast_to(weight, (len(idx),))
        return self.map(sp.csr_matrix((w, (np.arange(len(idx)), idx)),
                                      shape=(len(idx), self.R)), labels)

    def sel(self, labels):
        pos = {k: i for i, k in enumerate(self.labels)}
        return self.take([pos[k] for k in labels], labels=labels)

    def _con(self, lo, hi):
        return (self, lo, hi)

    __le__ = lambda s, o: (s - o)._con(-INF, 0.0)
    __ge__ = lambda s, o: (s - o)._con(0.0, INF)
    __eq__ = lambda s, o: (s - o)._con(0.0, 0.0)
    __hash__ = object.__hash__


class Var:
    def __init__(self, name, n, lb, ub, labels):
        self.name, self.n, self.labels = name, n, labels
        self.lb = np.broadcast_to(np.asarray(lb, float), (n,))
        self.ub = np.broadcast_to(np.asarray(ub, float), (n,))


class Model:
    def __init__(self):
        self.vars, self.groups, self.obj, self.tb, self.decl = {}, {}, {}, [], {}

    def var(self, name, n, lb=0.0, ub=INF, labels=None):
        v = self.vars[name] = Var(name, n, lb, ub, labels)
        v.eye = sp.identity(n, format='csr')
        e = Expr({v: v.eye}, np.zeros(n), labels)
        e.var = v
        return e

    def const(self, values, labels=None):
        return Expr({}, np.atleast_1d(np.asarray(values, float)), labels)

    def subject_to(self, name, con, lo=None, hi=None, soft=None, band=INF, relax=1.0):
        """A named row group: ``con`` is ``a <= b`` etc., or an expression with lo/hi.
        ``soft``: penalty per unit of violation, up to ``band``; ``relax``: weight in the
        infeasibility explanation."""
        e, l, h = (con, -INF if lo is None else lo, INF if hi is None else hi) \
            if isinstance(con, Expr) else con
        l = np.broadcast_to(np.asarray(l, float) - e.const, (e.R,))
        h = np.broadcast_to(np.asarray(h, float) - e.const, (e.R,))
        self.groups[name] = dict(e=e, lo=l, hi=h, soft=soft, band=band, relax=relax)

    def minimize(self, **terms):
        self.obj.update(terms)

    def tiebreak(self, e, w):
        self.tb.append((e.var, np.asarray(w, float)))

    def declare(self, e, lot=None, min_ticket=None, max_names=None, weight=None):
        self.decl[e.var.name] = dict(lot=lot, min=min_ticket, K=max_names, w=weight)

    # ------------------------------------------------------------------ compile
    def compile(self):
        cols, n = {}, 0
        for v in self.vars.values():
            cols[v.name], n = n, n + v.n
        lb = np.concatenate([v.lb for v in self.vars.values()])
        ub = np.concatenate([v.ub for v in self.vars.values()])
        r_, c_, d_, lo, hi, cost, rows, slack = [], [], [], [], [], [], [], []
        r0 = 0
        for name, g in self.groups.items():
            e = g['e']
            for v, m in e.terms.items():
                m = m.tocoo()
                r_.append(m.row + r0); c_.append(m.col + cols[v.name]); d_.append(m.data)
            if g['soft'] is not None:                       # under/over slack columns
                for sgn in (1.0, -1.0):
                    r_.append(np.arange(r0, r0 + e.R)); c_.append(np.arange(n, n + e.R))
                    d_.append(np.full(e.R, sgn))
                    slack.append((name, 'under' if sgn > 0 else 'over', n, e.R))
                    lb = np.append(lb, np.zeros(e.R))
                    ub = np.append(ub, np.broadcast_to(g['band'], (e.R,)))
                    n += e.R
            rows.append((name, r0, e.R))
            lo.append(g['lo']); hi.append(g['hi'])
            r0 += e.R
        A = sp.csc_matrix((np.concatenate(d_), (np.concatenate(r_), np.concatenate(c_))),
                          shape=(r0, n))
        parts, const = {}, {}
        for k, e in self.obj.items():                       # named scalar terms
            c = np.zeros(n)
            for v, m in e.terms.items():
                c[cols[v.name]:cols[v.name] + v.n] += m.toarray().ravel()
            parts[k], const[k] = c, float(e.const.sum())
        cost = sum(parts.values()) if parts else np.zeros(n)
        tb = np.zeros(n)
        for v, w in self.tb:
            tb[cols[v.name]:cols[v.name] + v.n] += w
        for name, side, s, R in slack:
            cost[s:s + R] += self.groups[name]['soft']
        return dict(A=A, lo=np.concatenate(lo), hi=np.concatenate(hi), lb=lb, ub=ub,
                    cost=cost, tb=tb, parts=parts, const=const, cols=cols, rows=rows,
                    slack=slack, n=n)

    def row_name(self, lp, i):
        for name, r0, R in lp['rows']:
            if r0 <= i < r0 + R:
                lab = self.groups[name]['e'].labels
                return name if lab is None and R == 1 else f'{name}[{i - r0 if lab is None else lab[i - r0]}]'

    # ------------------------------------------------------------------ solve
    def solve(self, method='lp', options=None, explain=True):
        lp = self.compile()
        r = highs(lp, lp['lb'], lp['ub'], options)
        if r['status'] == 'Optimal' and method == 'round' and self.decl:
            r = self._repair(lp, r, options)
        sol = Solution(self, lp, r)
        if r['status'] == 'Infeasible' and explain:
            sol.relaxation = self.explain(lp, options=options)
        return sol

    def explain(self, lp=None, fix=None, options=None):
        """Elastic LP: a slack on every finite row bound, weighted by the group's ``relax``;
        returns (result, [(name[label], 'lower'|'upper', amount)]) largest first."""
        lp = lp or self.compile()
        A, (m, n) = lp['A'], lp['A'].shape
        rl, rh = np.nonzero(np.isfinite(lp['lo']))[0], np.nonzero(np.isfinite(lp['hi']))[0]
        w = np.concatenate([np.full(R, self.groups[k]['relax']) for k, _, R in lp['rows']])
        E = sp.hstack([A, sp.csc_matrix((np.ones(len(rl)), (rl, np.arange(len(rl)))), (m, len(rl))),
                       sp.csc_matrix((-np.ones(len(rh)), (rh, np.arange(len(rh)))), (m, len(rh)))],
                      format='csc')
        big = 1e3 * max(1.0, np.abs(lp['cost']).max(initial=0.0))
        lb, ub = lp['lb'].copy(), lp['ub'].copy()
        for k, v in (fix or {}).items():
            s = lp['cols'][k]
            lb[s:s + len(v)] = ub[s:s + len(v)] = v
        e = dict(lp, A=E, cost=np.concatenate([lp['cost'] + lp['tb'], big * w[rl], big * w[rh]]),
                 tb=np.zeros(n + len(rl) + len(rh)))
        r = highs(e, np.concatenate([lb, np.zeros(len(rl) + len(rh))]),
                  np.concatenate([ub, np.full(len(rl) + len(rh), INF)]), options)
        s = r['x'][n:]
        v = [(self.row_name(lp, int(i)), side, float(x)) for i, side, x in
             zip(np.concatenate([rl, rh]), ['lower'] * len(rl) + ['upper'] * len(rh), s) if x > 1e-9]
        r['x'] = r['x'][:n]
        return r, sorted(v, key=lambda t: -t[2])

    def check(self, values, options=None):
        """A plan (e.g. a rule's): fix the given blocks, complete the others at their best
        values; rows that cannot hold, by name and amount, and the objective by term."""
        lp = self.compile()
        r, viol = self.explain(lp, fix=values, options=options)
        sol = Solution(self, lp, r)
        sol.violations = viol
        return sol

    def _repair(self, lp, r0, options):
        """Round-and-repair: keep the LP's support (min tickets, the K largest names), re-solve
        on it, round down to lots and re-solve with those columns fixed."""
        lb, ub = lp['lb'].copy(), lp['ub'].copy()
        for k, d in self.decl.items():
            s, n = lp['cols'][k], self.vars[k].n
            x = r0['x'][s:s + n]
            mn = np.zeros(n) if d['min'] is None else np.asarray(d['min'], float)
            keep = np.nonzero((x > 1e-9) & (x >= mn * (1 - 1e-12)))[0]
            if d['K'] is not None and len(keep) > d['K']:
                w = np.ones(n) if d['w'] is None else np.asarray(d['w'])
                keep = keep[np.argsort(-x[keep] * w[keep], kind='stable')[:d['K']]]
            ub[s:s + n] = 0.0; ub[s + keep] = lp['ub'][s + keep]
            lb[s:s + n] = 0.0; lb[s + keep] = mn[keep]
        r = highs(lp, lb, ub, options)
        for k, d in self.decl.items():
            if r['status'] == 'Optimal' and d['lot'] is not None:
                s, n = lp['cols'][k], self.vars[k].n
                x = np.floor(r['x'][s:s + n] / d['lot'] * (1 + 1e-12)) * d['lot']
                lb[s:s + n] = ub[s:s + n] = np.where(x < lb[s:s + n], 0.0, x)
                r = highs(lp, lb, ub, options)
        return r


def highs(lp, lb, ub, options=None):
    h = highspy.Highs()
    for k, v in dict(OPTS, **(options or {})).items():
        h.setOptionValue(k, v)
    A, inf = lp['A'], highspy.kHighsInf
    cl = lambda a: np.clip(a, -inf, inf)
    h.passModel(A.shape[1], A.shape[0], A.nnz, 1, 1, 0.0, cl(lp['cost'] + lp['tb']), cl(lb),
                cl(ub), cl(lp['lo']), cl(lp['hi']), A.indptr[:-1].astype(np.int32),
                A.indices.astype(np.int32), A.data, np.zeros(A.shape[1], np.int32))
    h.run()
    s = h.getSolution()
    return dict(status=h.modelStatusToString(h.getModelStatus()), x=np.array(s.col_value),
                y=np.array(s.row_dual), act=np.array(s.row_value), highs=h)


class Solution:
    def __init__(self, m, lp, r):
        self.m, self.lp, self.r, self.status = m, lp, r, r['status']
        x = r['x']
        self.parts = {k: float(c @ x + lp['const'][k]) for k, c in lp['parts'].items()}
        soft = sum(float(lp['cost'][s:s + R] @ x[s:s + R]) for _, _, s, R in lp['slack'])
        if soft:
            self.parts['soft penalties'] = soft
        self.objective = sum(self.parts.values())

    def __getitem__(self, e):
        s = self.lp['cols'][e.var.name]
        return self.r['x'][s:s + e.var.n]

    def eval(self, e):
        x, c = self.r['x'], self.lp['cols']
        return e.const + sum((m @ x[c[v.name]:c[v.name] + v.n] for v, m in e.terms.items()),
                             np.zeros(e.R))

    def row(self, name):
        _, r0, R = next(t for t in self.lp['rows'] if t[0] == name)
        sl = slice(r0, r0 + R)
        return dict(labels=self.m.groups[name]['e'].labels, activity=self.r['act'][sl],
                    lo=self.lp['lo'][sl], hi=self.lp['hi'][sl], dual=self.r['y'][sl])

    def binding(self, top=12, tol=1e-9):
        y = self.r['y']
        idx = [i for i in np.argsort(-np.abs(y), kind='stable')[:top] if abs(y[i]) > tol]
        return [(self.m.row_name(self.lp, int(i)), float(y[i])) for i in idx]

    def soft_use(self, tol=1e-9):
        out = []
        for name, side, s, R in self.lp['slack']:
            lab = self.m.groups[name]['e'].labels
            for i in np.nonzero(self.r['x'][s:s + R] > tol)[0]:
                out.append((f'{name}[{i if lab is None else lab[i]}]', side,
                            float(self.r['x'][s + i])))
        return out
