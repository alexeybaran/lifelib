"""Exported (standalone Python) runtime vs live modelx for scoped calls.

Run:  /home/user/alm_build/p-scope/venv/bin/python r06_export_divergence.py

1. Use case B (the design's premium calibration, test_premium_groups_solved_in_scope):
   the domain Cells Group.members(owner) takes the private Cell item.  Live: scoped,
   nothing kept.  Export: a durable dict entry per Cell item -> every private root
   (and all values cached in it) is retained.
2. A scoped Cells call Q.level(_space): live scoped; export durable, retains roots.
3. A scoped collect keyed by a Cells of the item (_space.need) rather than _space:
   live scoped (key_owner accepts bound methods / Cells); export scope_of only looks
   at BaseSpace objects -> durable cache entry keyed by a released root's method.
Answers agree in all three; the difference is retention (the property the feature exists for).
"""
import gc
import importlib
import shutil
import sys
import tempfile
import pathlib
import modelx as mx

tmp = pathlib.Path(tempfile.mkdtemp(prefix='pscope_export_'))
sys.path.insert(0, str(tmp))


class Solver:
    @staticmethod
    def least_feasible(pred, lo, hi, xtol):
        while hi - lo > xtol:
            mid = 0.5 * (lo + hi)
            if pred(mid):
                hi = mid
            else:
                lo = mid
        return hi


def _premium():
    return Solver.least_feasible(lambda x: Group.collect(_space, x).sum.resid >= 0.0, 0.0, 100.0, 1e-6)


def _members(owner):
    return tuple(j for j, g in cells_of.items() if g == owner.c)


def _probe2():
    return Trial.collect(_space.need, 50.0).sum.gap


def build():
    m = mx.new_model('ExportScope')
    Book = m.new_space('Book', formula=lambda i: None,
                       refs={'cells_of': {1: 'a', 2: 'b', 3: 'a', 4: 'c', 5: 'a'}})
    Book.new_cells('premium', lambda x: x * i)
    Group = m.new_space('Group', formula=lambda owner, i, x: None,
                        refs={'cells_of': Book.cells_of, 'Book': Book})
    Group.new_cells('members', _members)
    Group.new_cells('resid', lambda: Book[i].premium(x) - 10.0)
    Group.set_collect(over={'i': 'members'}, outputs=lambda: {'sum': {'resid': resid()}})
    Cell = m.new_space('Cell', formula=lambda c: None, refs={
        'Group': Group, 'Solver': Solver, 'cells': ('a', 'b', 'c')})
    Cell.new_cells('premium', _premium)
    Cell.set_collect(over={'c': 'cells'}, outputs=lambda: {'individual': {'x': premium()}})

    Q = m.new_space('Q')
    Q.new_cells('level', lambda path: 10.0 * path.k)
    Trial = m.new_space('Trial', formula=lambda need, x, one: None, refs={'ones': (0,)})
    Trial.new_cells('gap', lambda: x - need())
    Trial.set_collect(over={'one': 'ones'}, outputs=lambda: {'sum': {'gap': gap()}})
    Path = m.new_space('Path', formula=lambda k: None,
                       refs={'Q': Q, 'Trial': Trial, 'ks': (1, 2, 3)})
    Path.new_cells('need', lambda: 100.0 * k)
    Path.new_cells('lvl', lambda: Q.level(_space))
    Path.new_cells('probe', _probe2)
    Path.set_collect(over={'k': 'ks'}, outputs=lambda: {'individual': {'lvl': lvl(), 'probe': probe()}})
    return m


m = build()
live_b = {c: r.x for c, r in m.Cell.collect().individual.items()}
live_p = {k: (r.lvl, r.probe) for k, r in m.Path.collect().individual.items()}
print('live: Group.members entries', len(m.Group.members), '| Q.level entries', len(m.Q.level),
      '| Trial results', len(m.Trial._impl.collect_runner.data))
m.export(tmp / 'export_scope')
m.close()

e = importlib.import_module('export_scope').mx_model
exp_b = {c: r.x for c, r in e.Cell.collect().individual.items()}
exp_p = {k: (r.lvl, r.probe) for k, r in e.Path.collect().individual.items()}
gc.collect()
print('answers equal live:', exp_b == live_b, exp_p == live_p)
print('export: Group._v_members entries', len(e.Group._v_members),
      '| Q._v_level entries', len(e.Q._v_level),
      '| Trial._mx_collect_cache entries', len(e.Trial._mx_collect_cache),
      '| Group._mx_collect_cache entries', len(e.Group._mx_collect_cache))
alive = [o for o in gc.get_objects() if type(o).__name__ in ('_c_Cell', '_c_Path')]
print('export: Cell/Path objects alive after collect():', len(alive),
      '(1 static each expected = 2)')
shutil.rmtree(tmp, ignore_errors=True)
