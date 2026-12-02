"""Can a private item reach a durable cache?  Holes in ``key_owner``'s search.

Run with the patched build and with the base build to compare:
  /home/user/alm_build/p-scope/venv/bin/python r05_escape.py
  PYTHONPATH=/home/user/alm_build/p-scope-review/base /home/user/alm_build/p-scope/venv/bin/python r05_escape.py

key_owner searches exact tuples and frozensets for Interfaces, Namespaces and
bound methods of CellsImpl.  A tuple subclass (namedtuple), a closure, a
functools.partial, or any custom container is not searched, so the call is
treated as durable: the durable cache keeps the private item alive after the
collect returns (I1 "no durable cache holds a key containing a private object"
does not hold).  These holes exist in the base commit as well (same search),
but the patch states I1 as an invariant and widens what passes through.
"""
import collections
import functools
import gc
import weakref
import modelx as mx

Pair = collections.namedtuple('Pair', 'item x')


def _closure():
    return Q.keep(lambda: _space)


def _partial():
    return Q.keep(functools.partial(max, _space))


def run(label, formula, extra=None):
    m = mx.new_model()
    P = m.new_space('P', formula=lambda i: None, refs={'ids': (1, 2)})
    Q = m.new_space('Q', refs={'Pair': Pair, 'functools': functools})
    P.Q = Q
    P.Pair = Pair
    P.functools = functools
    P.new_cells('cf', lambda: 10.0 * i)
    Q.new_cells('keep', lambda arg: 1.0)                  # stores nothing but its key
    Q.new_cells('read', lambda arg: arg.item.cf())        # reads through the namedtuple
    P.new_cells('value', formula)
    P.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'v': value()}})
    try:
        r = P.collect().sum.v
    except Exception as e:
        r = '%s: %s' % (type(e).__name__, [l for l in str(e).splitlines() if 'Error' in l and 'formula execution' not in l][:1])
    gc.collect()
    keys = [k for cells in (Q.keep, Q.read) for k in cells._impl.data]
    print('%-34s result=%-60s durable keys=%s' % (label, r, keys))
    m.close()


run('namedtuple, callee only keys', lambda: Q.keep(Pair(_space, 1)))
run('namedtuple, callee reads item', lambda: Q.read(Pair(_space, 1)))
run('closure over _space', _closure)
run('functools.partial over _space', _partial)
run('plain tuple (searched)', lambda: Q.keep((_space, 1)))

# ItemSpace creation keyed by the private item (spec 5.3 says: still raises)
m = mx.new_model()
P = m.new_space('P', formula=lambda i: None, refs={'ids': (1,)})
O = m.new_space('O', formula=lambda owner: None)
O.new_cells('v', lambda: 1.0)
P.O = O
P.new_cells('value', lambda: O[_space].v())
P.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'v': value()}})
try:
    print('O[_space]:', P.collect().sum.v)
except Exception as e:
    print('O[_space]:', type(e).__name__, '|',
          [l for l in str(e).splitlines() if 'Error' in l][1:2])
m.close()
