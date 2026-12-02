"""Empty-domain results: what a formula written for a non-empty domain sees.

Run:  /home/user/alm_build/p-scope/venv/bin/python r03_empty_domain.py
"""
import numpy as np
import modelx as mx

m = mx.new_model()
C = m.new_space('C', formula=lambda i, live: None, refs={'np': np})
C.new_cells('cf', lambda: np.full(3, float(i)))
C.set_collect(over={'i': 'live'}, outputs=lambda: {
    'sum': {'cf': cf(), 'by': {'lapse': cf() * 0.1}}})

full, empty = C.collect((1, 2)), C.collect(())
print('non-empty  sum.cf      ', full.sum.cf, ' sum.by.lapse', full.sum.by['lapse'])


def attempt(label, fn):
    try:
        print('%-38s -> %r' % (label, fn()))
    except Exception as e:
        print('%-38s -> %s: %s' % (label, type(e).__name__, e))


attempt('empty sum.cf', lambda: empty.sum.cf)
attempt('empty sum.cf[0]   (array field)', lambda: empty.sum.cf[0])
attempt('empty sum.cf.sum() (array field)', lambda: empty.sum.cf.sum())
attempt("empty sum.by['lapse'] (nested field)", lambda: empty.sum.by['lapse'])
attempt('empty sum.cff      (typo)', lambda: empty.sum.cff)
attempt('non-empty sum.cff  (typo)', lambda: full.sum.cff)
attempt("empty individual", lambda: empty.individual)
attempt("hasattr(full, 'individual')", lambda: hasattr(full, 'individual'))
attempt("hasattr(empty, 'individual')", lambda: hasattr(empty, 'individual'))
attempt("hasattr(empty.sum, 'anything')", lambda: hasattr(empty.sum, 'anything'))
attempt("getattr(empty.sum,'x',None) ", lambda: getattr(empty.sum, 'x', None))
attempt("list(full.sum)", lambda: list(full.sum))
attempt("list(empty.sum)", lambda: list(empty.sum))
attempt("full == C.collect((1, 2))", lambda: full == C.collect((1, 2)))
attempt("empty.sum.cf + full.sum.cf", lambda: empty.sum.cf + full.sum.cf)
m.close()

# An outputs formula with only 'individual': the empty result still has 'sum'.
m = mx.new_model()
D = m.new_space('D', formula=lambda i, live: None)
D.new_cells('x', lambda: i)
D.set_collect(over={'i': 'live'}, outputs=lambda: {'individual': {'x': x()}})
attempt("individual-only, non-empty: .sum", lambda: D.collect((1,)).sum)
attempt("individual-only, empty:     .sum.x", lambda: D.collect(()).sum.x)
import pickle
attempt("pickle round trip of empty.sum.anything",
        lambda: pickle.loads(pickle.dumps(D.collect(()))).sum.anything)
m.close()
