"""almopt.text -- the model and its answer as text: ``m.show(name)``, ``m.to_lp()``,
``sol.report()``."""
import re

import numpy as np

from .lp import label_of


def _fmt(v, digits=6):
    return f'{v:+.{digits}g}'


def _bounds(lo, hi):
    if lo == hi:
        return f'= {hi:.6g}'
    if np.isneginf(lo):
        return f'<= {hi:.6g}'
    if np.isposinf(hi):
        return f'>= {lo:.6g}'
    return f'in [{lo:.6g}, {hi:.6g}]'


def _row_terms(m, g, r):
    out = []
    for t in g.part.terms:
        rr, cc, vv = t.triplets(g.R)
        sel = rr == r
        for c, v in zip(cc[sel], vv[sel]):
            out.append((t.blk, int(c), float(v)))
    return out


def show_group(m, g, rows=8, terms=8):
    lines = [f'{g.name}: {g.R} row(s) over {g.part.space or "scalar"}'
             + (f', soft (penalty {np.max(g.soft):.3g})' if g.soft is not None else '')
             + (f', tier {g.tier}' if g.tier is not None else '')]
    for r in range(min(rows, g.R)):
        lab = m.decode(g.part.space, g.part.codes[r])
        tt = _row_terms(m, g, r)
        tt.sort(key=lambda z: -abs(z[2]))
        body = ' '.join(f'{_fmt(v)} {b.name}[{label_of(m, b.ix, c)}]' for b, c, v in tt[:terms])
        more = f' ... ({len(tt) - terms} more)' if len(tt) > terms else ''
        name = f'{g.name}[{lab}]' if lab else g.name
        lines.append(f'  {name}: {body or "0"}{more} {_bounds(g.lo[r], g.hi[r])}')
    if g.R > rows:
        lines.append(f'  ... ({g.R - rows} more rows)')
    return '\n'.join(lines)


def show(m, name=None, rows=8, terms=8):
    """One group, or the whole model: blocks, objective terms, groups."""
    if name is not None:
        if name not in m.cons:
            raise KeyError(f'no constraint group {name!r}; groups are {list(m.cons)}')
        return show_group(m, m.cons[name], rows, terms)
    lines = [f'model {m.name!r}: {"minimize" if m.sense > 0 else "maximize"}']
    for k, e in m.obj_terms.items():
        p = e.one()
        n = sum(len(t.triplets(1)[0]) for t in p.terms)
        lines.append(f'  objective term {k}: {n} coefficient(s), constant {p.const.sum():.6g}')
    lines.append('blocks:')
    for b in m.blocks.values():
        kind = f' ({b.origin})' if b.origin else ''
        lines.append(f'  {b.name}{kind}: {b.n} over {b.ix.space or "scalar"}')
    lines.append('constraints:')
    for g in m.cons.values():
        lines.append(show_group(m, g, rows=min(rows, 3), terms=terms))
    lines += [f'note: {n}' for n in m.notes]
    return '\n'.join(lines)


_BAD = re.compile(r'[^A-Za-z0-9_.\[\],]')


def _lpname(s):
    s = _BAD.sub('_', s).replace('[', '(').replace(']', ')').replace(',', ';')
    return s if s and not s[0].isdigit() else '_' + s


def to_lp(m):
    """CPLEX LP format: the whole compiled model with readable names."""
    lp = m.compile()
    cname = [_lpname(lp.col_name(j)) for j in range(lp.ncol)]
    cost = lp.cost + lp.tb
    out = ['\\ almopt model ' + m.name, 'Minimize', ' obj: ' + ' '.join(
        f'{_fmt(cost[j], 17)} {cname[j]}' for j in np.nonzero(cost)[0]) or ' obj: 0', 'Subject To']
    A = _row_major(lp)
    for i in range(lp.nrow):
        cols, vals = A[i]
        body = ' '.join(f'{_fmt(v, 17)} {cname[c]}' for c, v in zip(cols, vals)) or '0 ' + cname[0]
        nm = _lpname(lp.row_name(i))
        lo, hi = lp.row_lo[i], lp.row_hi[i]
        if lo == hi:
            out.append(f' {nm}: {body} = {hi:.17g}')
        elif np.isneginf(lo):
            out.append(f' {nm}: {body} <= {hi:.17g}')
        elif np.isposinf(hi):
            out.append(f' {nm}: {body} >= {lo:.17g}')
        else:
            out += [f' {nm}.lo: {body} >= {lo:.17g}', f' {nm}.hi: {body} <= {hi:.17g}']
    out.append('Bounds')
    for j in range(lp.ncol):
        lb, ub = lp.col_lb[j], lp.col_ub[j]
        lbs = '-inf' if np.isneginf(lb) else f'{lb:.17g}'
        ubs = '+inf' if np.isposinf(ub) else f'{ub:.17g}'
        out.append(f' {lbs} <= {cname[j]} <= {ubs}')
    out.append('End')
    return '\n'.join(out)


def _row_major(lp):
    import scipy.sparse as sp
    A = sp.csc_matrix((lp.A_data, lp.A_indices, lp.A_indptr), shape=(lp.nrow, lp.ncol)).tocsr()
    return [(A.indices[A.indptr[i]:A.indptr[i + 1]], A.data[A.indptr[i]:A.indptr[i + 1]])
            for i in range(lp.nrow)]


def report(sol, top=10):
    """The answer in the mandate's terms: status, objective by term, binding rows with their
    shadow prices, soft rows in use, goal tiers, relaxation or unbounded columns."""
    m = sol.m
    L = [f'{m.name}: {sol.status}, objective {sol.objective:.8g}'
         f' ({"min" if m.sense > 0 else "max"})']
    for k, v in sol.parts.items():
        L.append(f'  {k:<24s} {v:14.6g}')
    b = sol.binding(top) if sol.status in ('optimal', 'checked') else []
    if b:
        L.append(f'binding rows (of {sol.n_binding}), by |shadow price| '
                 f'= change of the objective per unit of the bound:')
        for name, d, act, lo, hi in b:
            L.append(f'  {name:<32s} dual {d:+.4g}  at {act:.6g}  ({_bounds(lo, hi)})')
    s = sol.soft_use()
    if s:
        L.append(f'soft rows in use ({len(s)}):')
        for name, side, amt, pen in sorted(s, key=lambda z: -z[3])[:top]:
            L.append(f'  {name:<32s} {side:<5s} by {amt:.6g}  costs {pen:.6g}')
    for t in sol.tiers:
        L.append(f'goal tier {t["tier"]}: penalty {t["penalty"]:.6g}'
                 f'{" -- binds the objective (dual %.3g)" % t["dual"] if t["binds"] else ""}')
    if sol.relaxation:
        L.append('the mandate cannot hold; the smallest weighted relaxation:')
        for name, side, amt in sol.relaxation[:top]:
            L.append(f'  {name:<32s} {side} bound moved by {amt:.6g}')
    if sol.diagnostics.get('unbounded'):
        L.append('the objective is unbounded; these columns run away (add a bound or a '
                 'constraint): ' + ', '.join(sol.diagnostics['unbounded'][:top]))
    for n in m.notes:
        L.append(f'note: {n}')
    return '\n'.join(L)
