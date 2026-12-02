"""A change to the Space formula of a collected Space leaves stale collect results.

Run with both builds:
  /home/user/alm_build/p-scope/venv/bin/python r10_space_formula_stale.py
  PYTHONPATH=/home/user/alm_build/p-scope-review/base /home/user/alm_build/p-scope/venv/bin/python r10_space_formula_stale.py

Inner's Space formula supplies a dynamic Reference ``bump`` that Inner's items read.
Changing Inner.formula (same signature, new bump) must change every result computed
from Inner's items.  Cases: Inner.collect() itself; Inner.collect(1) called durably
from Outer's items; Inner.collect(_space) called scoped from Outer's items (patch only).
"""
import modelx as mx


def f0(owner, j):
    return {'refs': {'bump': 0.0}}


def f5(owner, j):
    return {'refs': {'bump': 5.0}}


def run(mode):
    m = mx.new_model()
    Inner = m.new_space('Inner', formula=f0, refs={'js': (0,)})
    Inner.new_cells('v', lambda: 1.0 + bump)
    Inner.set_collect(over={'j': 'js'}, outputs=lambda: {'sum': {'v': v()}})
    Outer = m.new_space('Outer', formula=lambda i: None, refs={'ids': (1, 2), 'Inner': Inner})
    Outer.new_cells('w', {'top': lambda: 0.0,
                          'durable': lambda: Inner.collect(1).sum.v,
                          'scoped': lambda: Inner.collect(_space).sum.v}[mode])
    Outer.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'w': w()}})
    if mode == 'top':
        get = lambda: Inner.collect(1).sum.v
    else:
        get = lambda: Outer.collect().sum.w
    before = get()
    Inner.formula = f5
    after = get()
    fresh = mx.new_model()
    m.close()
    print('%-8s before %-5s after edit %-5s  -> %s' % (
        mode, before, after, 'stale' if after == before else 'recomputed'))
    fresh.close()


run('top')
run('durable')
try:
    run('scoped')
except Exception as e:
    print('scoped   ', type(e).__name__, str(e).splitlines()[0][:100])


# Same root cause: a signature change or del_formula of the scoped callee should make
# Outer.collect() raise "stale declaration"; it returns the cached value instead.
def g_renamed(owner, jj):
    return None


for label, edit in (('rename collected parameter', lambda S: setattr(S, 'formula', g_renamed)),
                    ('del_formula', lambda S: S.del_formula())):
    for mode in ('durable', 'scoped'):
        m = mx.new_model()
        Inner = m.new_space('Inner', formula=f0, refs={'js': (0,)})
        Inner.new_cells('v', lambda: 1.0 + bump)
        Inner.set_collect(over={'j': 'js'}, outputs=lambda: {'sum': {'v': v()}})
        Outer = m.new_space('Outer', formula=lambda i: None, refs={'ids': (1, 2), 'Inner': Inner})
        Outer.new_cells('w', {'durable': lambda: Inner.collect(1).sum.v,
                              'scoped': lambda: Inner.collect(_space).sum.v}[mode])
        Outer.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'w': w()}})
        Outer.collect()
        edit(Inner)
        try:
            out = 'returned %r (stale)' % Outer.collect().sum.w
        except Exception as e:
            out = 'raised %s' % [l for l in str(e).splitlines() if 'Error' in l][1:2]
        print('%-27s %-8s -> %s' % (label, mode, out[:110]))
        m.close()
