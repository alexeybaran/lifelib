"""Reproducer: a collect item that (indirectly) needs another collect of the same Space.

X[i, v] is collected over i. For v > 0 an item reads its state from H.state(i), which reads
X.collect(0) (the path run). X-ABS's conditional loan views have exactly this shape (Loan[i, view]
-> Hist.st -> Loan.collect(path view)). Case A: X.collect(0) is evaluated first, then
X.collect(1) (what X-ABS does: Pool pre-evaluates Hist.res). Case B: X.collect(1) cold.
usage: python repro_nested_collect.py [export]
"""
import sys
import tempfile

import modelx as mx


def build():
    m = mx.new_model('Nest')
    h = m.new_space('H')
    x = m.new_space('X', formula=lambda i, v: None, refs={'ids': (0, 1, 2), 'H': h})
    x.new_cells('val', lambda: 10.0 * i if v == 0 else H.state(i) + v)
    h.X = x
    h.new_cells('state', lambda i: X.collect(0).individual[i].val)
    x.set_collect(over={'i': 'ids'}, outputs=lambda: {'individual': {'val': val()},
                                                      'sum': {'val': val()}})
    return m


def run(m, warm):
    try:
        if warm:
            m.X.collect(0)
        return ('ok', m.X.collect(1).sum.val)
    except Exception as e:      # noqa: BLE001
        return ('raises', f'{type(e).__name__}: {str(e).splitlines()[0][:160]}')


if __name__ == '__main__':
    exported = len(sys.argv) > 1 and sys.argv[1] == 'export'
    for warm in (True, False):
        m = build()
        if exported:
            d = tempfile.mkdtemp()
            m.export(d + '/NestPkg')
            m.close()
            sys.path.insert(0, d)
            import importlib
            pkg = importlib.import_module('NestPkg')
            mm = type(pkg.mx_model)()
            print('export', 'warm' if warm else 'cold', run(mm, warm))
            sys.path.pop(0)
            sys.modules.pop('NestPkg', None)
        else:
            print('live', 'warm' if warm else 'cold', run(m, warm))
            m.close()
