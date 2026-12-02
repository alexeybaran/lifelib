"""The formula traceback of an error raised through scoped Cells loses its lines.

Run:  /home/user/alm_build/p-scope/venv/bin/python r02_traceback_mislabel.py

ErrorStack (executor.py) pairs each traceback frame that follows a frame named
``on_eval_formula`` with the next node of ``rolledback``.  A scoped Cells is
evaluated by ``CellsImpl.on_eval_scoped``, so its formula frame is never paired,
while its node *is* pushed to ``rolledback``.  The two variants below run the
same chain inside a collect item; only the first argument differs (the item
itself -> scoped; the int coordinate -> durable).  (Collect tracebacks are
already shifted by one in the base commit; that is not this finding.)
"""
import modelx as mx


def q_outer(item, n):
    y = n + 1
    return inner(item, n) + y          # Q.outer line 3


def q_inner(item, n):
    x = n
    return 1 / (x - x)                   # Q.inner line 3: ZeroDivisionError


def run(arg):
    m = mx.new_model()
    P = m.new_space('P', formula=lambda i: None, refs={'ids': (1,)})
    Q = m.new_space('Q')
    P.Q = Q
    Q.new_cells('outer', q_outer)
    Q.new_cells('inner', q_inner)
    P.new_cells('value', {'scoped': lambda: Q.outer(_space, 3),
                          'durable': lambda: Q.outer(i, 3)}[arg])
    P.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'v': value()}})
    try:
        P.collect()
    except Exception as e:
        msg = str(e)
        print('=' * 10, arg)
        print(msg[msg.index('Formula traceback'):])
    m.close()


run('durable')
run('scoped')
