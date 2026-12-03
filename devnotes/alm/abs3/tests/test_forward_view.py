"""A run opening from another run's state on another path (core change 4).

A forward view of G2++ path 1 from node 12 (``views.forward_id(1, 12)``: path 1's history up
to node 12, the curve observed there carried forward after it) opens from the state of a run
on path 1 at node 12 (``FromRun(1, 6, 11)``).  The tranches it holds must be those of the
forward view -- receipts, values and expectations after node 12 on the forward view's market --
not path 1's: path 1's realised receipts after node 12 are its future, unknown at node 12 and
not the forward view's.  Before core change 4 the carried FlowBook was path 1's.
"""
import numpy as np

import fixture as F


def test_forward_view_holds_its_own_rows(m):
    R = m.Path[F.FWD1].Run[8]
    src = m.Path[1].Supplier.flowbook(-1)
    own = m.Path[F.FWD1].Supplier.flowbook(-1)
    # the two paths share the history: everything up to node 12 is the same
    assert np.array_equal(src.R[:, :12], own.R[:, :12])
    assert np.array_equal(src.V[:, :13], own.V[:, :13], equal_nan=True)
    # ... and not after it
    assert not np.allclose(src.R[:, 13:], own.R[:, 13:])
    held = R.cohort(-1).book
    rows = [r for r in range(held.npkg) if held.contracts[r]['deal'] == -1]
    assert np.array_equal(held.R[rows], own.R)
    assert np.array_equal(held.V[rows], own.V, equal_nan=True)
    # what the run receives after node 12 is the forward view's
    q = R.qty(12)[-1]
    assert np.array_equal(R.cohort_R(-1)[:, 13:20], held.R[:, 13:20])
    # the stable ids and the price paid are carried
    assert np.array_equal(held.pk_origin, m.Path[1].Run[6].cohort(-1).book.pk_origin)
