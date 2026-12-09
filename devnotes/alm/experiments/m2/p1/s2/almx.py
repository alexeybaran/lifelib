"""Small helper FUNCTIONS for modelx-native assemblies (no construction interface): a
required-References check called from Cells, a factory that lets the step call a policy
written as Cells, and an assembly-time check of base Spaces (live modelx only: a formula
cannot see its Space's bases)."""
import dataclasses

import stubcore as core


def require(**named):
    """Raise, naming every required Reference still None (call it first in a Cell)."""
    missing = [k for k, v in named.items() if v is None]
    if missing:
        raise core.InputError(f'required References not set: {", ".join(missing)}')


def cells_policy(store, cell):
    """A policy for the step from a Cell ``cell(t)``: the month is copied into ``store`` (a dict
    the Cells read by month) and ``cell(t)`` is returned."""
    def policy(m):
        store[m.t] = dataclasses.replace(m, qty=m.qty.copy())
        return cell(m.t)
    policy.__name__ = f'cells:{getattr(cell, "name", getattr(cell, "__name__", "cell"))}'
    return policy


def check_bases(space, shared=('core', 'np', 'ax')):
    """Raise if two base Spaces of ``space`` define the same Cells, or the same Reference with
    different values: modelx then takes the first in ``bases`` without a word."""
    seen, dup = {}, {}
    for b in space.bases:
        for n in b.cells:
            if n in seen:
                dup.setdefault(n, [seen[n]]).append(b.name)
            seen.setdefault(n, b.name)
        for n, v in b.refs.items():
            if n in shared or n.startswith('_'):
                continue
            k = ('ref', n)
            if k in seen and seen[k][1] is not v:
                dup.setdefault(n, [seen[k][0]]).append(b.name)
            seen.setdefault(k, (b.name, v))
    if dup:
        raise ValueError(f'{space.name}: names defined by more than one base (the first listed '
                         f'wins): {dup}')
