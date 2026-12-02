"""Attaching a book to a scenario set: names -> the integers the kernels use, once.

Books store **names** (owner's decision, 2026-12-02): currencies, curve roles (discount,
projection, credit spread bucket roles), indices and netting sets.  ``attach(book, info, csa)``
looks each name up once in the scenario set's labels (``marketlib.SetInfo``) and in the CSA
table, checks that the names fit together (a discount role is in the leg's currency, a
projection role is the one its index projects on), and returns an ``Attached`` book whose
integer arrays are the set's codes.  A missing or inconsistent name raises ``LabelError``
naming the book, the kind and the name.  Nothing depends on the order of the set's roles.

An attachment is cached on the book per (set labels, CSA table): attaching the same book to a
derived set (conditional view, shifted or stressed set) with the same labels is free.
"""
from __future__ import annotations

import numpy as np

from . import legkern


class LabelError(KeyError):
    """A name on a book that the scenario set or the CSA table does not define."""

    def __str__(self):
        return str(self.args[0]) if self.args else 'label error'


def set_key(info):
    return info.key


class Attached:
    """A book attached to one scenario set's labels.  Read-only; every attribute not defined
    here is the underlying book's (``npkg``, ``pk_lo``, ``pk_ratio``, ``pk_last_pay``,
    ``contracts``, ...).

    Set codes: ``lg_ccy`` [leg] currency index of the set; ``pk_ccy`` [pkg]; ``pk_netting``
    [pkg] row of the CSA table (-1: none); ``kbook`` the kernel view (legkern.Book) with curve
    and index codes of the set.  ``key``: the labels it was attached to."""

    def __init__(self, book, kbook, lg_ccy, pk_ccy, pk_netting, key, csa_key, codes, sa=None):
        self.book = book
        self.kbook = kbook
        self.sa = sa or {}          # the set-coded leg arrays (lg_disc, lg_proj, lg_index, ...)
        self.lg_ccy = lg_ccy
        self.pk_ccy = pk_ccy
        self.pk_netting = pk_netting
        self.key = key
        self.csa_key = csa_key
        self.codes = codes          # kind -> array: local code -> set code

    def __getattr__(self, name):
        if name.startswith('__'):
            raise AttributeError(name)
        return getattr(self.book, name)

    def __reduce__(self):
        return (_reattach, (self.book, self.key, self.csa_key, self.codes,
                            self.lg_ccy, self.pk_ccy, self.pk_netting))

    def check(self, info):
        if info.key is not self.key and info.key != self.key:
            raise LabelError('book attached to a scenario set with other labels '
                             f'({self.key[:2]}) used on {info.key[:2]}')


def _reattach(book, key, csa_key, codes, lg_ccy, pk_ccy, pk_netting):
    a = _set_arrays(book.a, codes)
    return Attached(book, legkern.Book(a), lg_ccy, pk_ccy, pk_netting, key, csa_key, codes,
                    {k: a[k] for k in ('lg_ccy', 'lg_disc', 'lg_proj', 'lg_index')})


def _set_arrays(a, codes):
    out = dict(a)
    for col, kind in (('lg_ccy', 'ccy'), ('lg_disc', 'curve'), ('lg_proj', 'curve'),
                      ('lg_index', 'index')):
        x = np.asarray(a[col])
        m = codes[kind]
        y = np.full(len(x), -1, dtype=np.int32)
        ok = x >= 0
        y[ok] = m[x[ok]]
        out[col] = y
    return out


def _lookup(table, name, kind, what, book_label):
    try:
        return table.index(name) if isinstance(table, tuple) else table[name]
    except (ValueError, KeyError):
        opts = table if isinstance(table, tuple) else tuple(table)
        raise LabelError(f'{book_label}: {kind} {name!r} is not defined by the {what} '
                         f'(defined: {opts})') from None


def attach(book, info, csa=None, label='book'):
    """Resolve the book's names against ``info`` (marketlib.SetInfo) and ``csa``
    (portfoliolib.CSATable or None).  Returns an ``Attached`` (cached per labels)."""
    if isinstance(book, Attached):
        book = book.book
    csa_key = None if csa is None else csa.key
    ck = (info.key, csa_key)
    hit = book._att.get(ck)
    if hit is not None:
        return hit
    if getattr(book, 'kind', 'legs') == 'flows':
        from .flowbook import attach_flows
        att = attach_flows(book, info, csa, label)
        book._att[ck] = att
        return att
    names = book.names
    roles = info.roles
    codes = {
        'ccy': np.array([_lookup(info.currencies, n, 'currency', 'scenario set', label)
                         for n in names['ccy']], dtype=np.int64),
        'curve': np.array([_lookup(info.role_index, n, 'curve role', 'scenario set', label)
                           for n in names['curve']], dtype=np.int64),
        'index': np.array([_lookup(info.index_names, n, 'index', 'scenario set', label)
                           for n in names['index']], dtype=np.int64),
        'netting': np.array([_lookup(csa.names, n, 'netting set', 'CSA table', label)
                             for n in names['netting']] if csa is not None else [],
                            dtype=np.int64),
    }
    a = book.a
    # consistency: a discount curve is in the leg's currency (a projection role may discount:
    # single-curve swaps); a projection curve is a 'proj' role
    for l in range(book.nleg):
        ccy = names['ccy'][a['lg_ccy'][l]]
        r = roles[codes['curve'][a['lg_disc'][l]]]
        if r.ccy != ccy:
            raise LabelError(f'{label}: leg {l} in {ccy} discounts on {r.name!r} ({r.ccy})')
        if a['lg_proj'][l] >= 0:
            pr = roles[codes['curve'][a['lg_proj'][l]]]
            if pr.kind != 'proj':
                raise LabelError(f'{label}: leg {l} projects on {pr.name!r}, a {pr.kind} role')
    sa = _set_arrays(a, codes)
    lg_ccy = sa['lg_ccy'].astype(np.int64)
    pk_ccy = codes['ccy'][book.pk_ccy] if book.npkg else np.zeros(0, np.int64)
    if csa is None and len(names['netting']):
        pk_net = None          # valuation only: netting sets are resolved with a CSA table
    else:
        pk_net = np.where(book.pk_netting >= 0,
                          codes['netting'][np.maximum(book.pk_netting, 0)] if len(codes['netting'])
                          else -1, -1).astype(np.int64)
    att = Attached(book, legkern.Book(sa), lg_ccy, pk_ccy, pk_net, info.key, csa_key, codes,
                   {k: sa[k] for k in ('lg_ccy', 'lg_disc', 'lg_proj', 'lg_index')})
    book._att[ck] = att
    return att
