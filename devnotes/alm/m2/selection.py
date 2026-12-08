"""X17 (vi): the candidate set at a decision as a selection from the path's instrument
universe (an extension of ``universe``; same tables, same valuer).

The universe of a path holds the opening book and every instrument created at a decision.
At decision dm the rule or optimiser is offered (unchanged apart from this set):

  'new'       (a) the instruments created at dm: the decision's pool (today's behaviour; the
              pool is returned as it is, so runs are identical)
  'seasoned'  (b) the instruments created at dm plus every seasoned bond of the universe:
              created at an earlier decision, still paying after dm; bought at market price
              (its value at dm: the same price the rule sees, and the price paid)
  'tenor'     (c) seasoned bonds as in (b); at dm a new bond is created only where no
              seasoned bond of the same issuer and currency has a remaining life within
              ``tol`` months of the new bond's (derivative candidates are always created)

Seasoned candidates are bonds only (no derivative part): a seasoned swap or FX forward would
be entered off-market, which the plan's derivative entry cost does not cover.

Lots: a purchase is a cohort row as today: units, purchase month (the cohort's decision),
price paid per unit (``pk_cost``, the market value at purchase), and its instrument as
(source, source row) in the universe.  The same instrument can be held in several lots
(bought at issue and again seasoned); all its lots read one per-unit value per month from
the universe table.

Installed on a ``PathData``: ``path.pool`` returns the selection (an attached book of the
offered rows, new rows first), ``path.new_issues`` the decision's own pool (the universe's
source), ``path.cand_source(dm)`` the (source, source row) of each offered row.
"""
import numpy as np

from almcore import assetlib


class Selection:
    def __init__(self, path, mode, tol=6):
        if mode not in ('new', 'seasoned', 'tenor'):
            raise ValueError(f'selection {mode!r}')
        self.path = path
        self.mode = mode
        self.tol = int(tol)
        self.orig_pool = path.pool
        self.orig_drop = path.drop_pool
        pools = path.cap.pools
        self.decisions = sorted(k for k in pools if isinstance(k, int))
        self._info = {}
        self.created = {}           # dm -> rows of pool dm created (in the universe)
        self.src = {}               # dm -> (source ids, source rows) of the offered rows
        self.att = {}               # dm -> (attached selection, dcost)
        self.stats = {}             # dm -> sizes
        path.new_issues = self.orig_pool
        path.pool = self.pool
        path.drop_pool = self.drop_pool
        path.cand_source = self.cand_source

    # -- per pool: what the selection needs (raw book, no attach) ------------------------
    def info(self, dm):
        e = self._info.get(dm)
        if e is None:
            p = self.path.cap.pools[dm]
            b = p['book']
            bond = (np.asarray([x == 'BOND' for x in b.attr('type')], bool)
                    & ~np.asarray(b.pk_has_deriv, bool))
            e = self._info[dm] = dict(
                book=b, dcost=np.asarray(p['dcost'], float), bond=bond,
                last=np.asarray(b.pk_last_month, np.int64),
                issuer=np.asarray([str(x) for x in b.attr('issuer')]),
                ccy=np.asarray([str(x) for x in b.attr('ccy')]))
        return e

    def _created(self, dm):
        c = self.created.get(dm)
        if c is not None:
            return c
        I = self.info(dm)
        n = I['book'].npkg
        if self.mode != 'tenor':
            c = np.arange(n, dtype=np.int64)
        else:
            keep = np.ones(n, bool)
            seas = self._seasoned(dm)
            if seas:
                # remaining life (months after dm) of the seasoned bonds, by (issuer, ccy)
                by = {}
                for d2, rows in seas:
                    J = self.info(d2)
                    for r in rows:
                        by.setdefault((J['issuer'][r], J['ccy'][r]), []).append(J['last'][r] - dm)
                by = {k: np.asarray(v) for k, v in by.items()}
                for r in np.flatnonzero(I['bond']):
                    v = by.get((I['issuer'][r], I['ccy'][r]))
                    if v is not None and np.any(np.abs(v - (I['last'][r] - dm)) <= self.tol):
                        keep[r] = False
            c = np.flatnonzero(keep).astype(np.int64)
        self.created[dm] = c
        return c

    def _seasoned(self, dm):
        """[(earlier decision, its created bond rows still paying after dm)]."""
        out = []
        for d2 in self.decisions:
            if d2 >= dm:
                break
            J = self.info(d2)
            rows = self._created(d2)
            rows = rows[J['bond'][rows] & (J['last'][rows] > dm)]
            if len(rows):
                out.append((d2, rows))
        return out

    # -- the path's interface --------------------------------------------------------------
    def pool(self, dm):
        a = self.att.get(dm)
        if a is not None:
            return a
        if self.mode == 'new':
            a = self.orig_pool(dm)
            n = a[0].npkg
            self.src[dm] = (np.full(n, dm + 1, np.int64), np.arange(n, dtype=np.int64))
            self.created[dm] = np.arange(n, dtype=np.int64)
            self.stats[dm] = dict(new=n, seasoned=0, offered=n, created=n)
            self.att[dm] = a
            return a
        I = self.info(dm)
        new = self._created(dm)
        seas = self._seasoned(dm) if self.mode in ('seasoned', 'tenor') else []
        parts = [(I['book'], new)] + [(self.info(d2)['book'], rows) for d2, rows in seas]
        (book, _), = assetlib.merge(parts)
        ns = sum(len(r) for _, r in seas)
        src = np.concatenate([np.full(len(new), dm + 1, np.int64)]
                             + [np.full(len(r), d2 + 1, np.int64) for d2, r in seas])
        row = np.concatenate([new] + [r for _, r in seas]).astype(np.int64)
        dcost = np.concatenate([I['dcost'][new], np.zeros(ns)])
        att = self.path.attach(book, f'candidates at node {dm + 1} ({self.mode})')
        self.src[dm] = (src, row)
        self.stats[dm] = dict(new=int(len(new)), seasoned=int(ns), offered=int(len(new) + ns),
                              created=int(len(new)), pool=int(I['book'].npkg))
        a = self.att[dm] = (att, dcost)
        return a

    def drop_pool(self, dm):
        self.att.pop(dm, None)
        self.orig_drop(dm)

    def cand_source(self, dm):
        return self.src.get(dm)

    def universe_size(self):
        """Instruments created over the path (decisions reached), by kind."""
        n = sum(len(v) for v in self.created.values())
        return dict(created=int(n), pools_full=int(sum(self.info(d)['book'].npkg
                                                       for d in self.created)),
                    decisions=len(self.created))
