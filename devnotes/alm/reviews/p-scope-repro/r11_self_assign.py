"""A scoped Cells formula that assigns its own value (``me[item, n] = v`` with a Reference me = Q.g, which
CellsImpl.set_value_from_key allows for the node on top of the call stack)
stores into the callee's *durable* data with a private key.

Run:  /home/user/alm_build/p-scope/venv/bin/python r11_self_assign.py
"""
import modelx as mx


def g(item, n):
    me[item, n] = 2.0 * n
    return 2.0 * n


m = mx.new_model()
P = m.new_space('P', formula=lambda i: None, refs={'ids': (1, 2)})
Q = m.new_space('Q')
P.Q = Q
Q.new_cells('g', g)
Q.me = Q.g
P.new_cells('value', lambda: Q.g(_space, 3))
P.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'v': value()}})
print('collect:', P.collect().sum.v)
print('Q.g durable data keys after collect:', list(Q.g._impl.data))
try:
    m._impl._check_sanity()
    print('_check_sanity passed')
except Exception as e:
    print('_check_sanity:', type(e).__name__, e)
m.close()
