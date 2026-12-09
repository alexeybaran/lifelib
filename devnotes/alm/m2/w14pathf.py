"""W14: W0's path Cells with the liability stress index ``lshock`` and a forward start's
value ``v_start()``.

W0: the path item's Cells -- formulas of the ItemSpace ``Path[p]`` of the base model (``w0alm``).

One item per path.  Its formula (``w0alm._path_item``) makes the path's References with
``setup.make(inputs, p)`` (``w0path``): the kernel's path table ``tb`` (read-only to the runs),
the liability source ``src``, the runs' scalars and read-only arrays.  The Cells below are the
liability link (N3's ``Liab``, now per path item): the liability results are read once per path
from the liability model (or the captured arrays in its shape), one-way.

References: per item -- tb, src (``collect(-1, scen_id, -1).sum`` with ``pv``, the book's
liability PV at the valuation date on the base curve, and ``cf[k]``, its base-curve net cash flow
of month k after the close, company view), scen_id, T, ratio, tape_target, has_tape_target, and
the runs' values; static -- setup, inputs, np.
"""


def liab_res():
    """The liability model's collected sums on this path (base curve, valuation date)."""
    return src.collect(-1, scen_id, lshock).sum


def liab_pv():
    """The book's liability PV at the valuation date (an obligation: > 0)."""
    return liab_res().pv


def liab_cf(t):
    """The book's net liability cash flow of month t (company view)."""
    return liab_res().cf[t]


def pay_vec():
    """Liability payments of months 0 .. T - 1 (cash paid: -cf(t)), one float64 array, read by
    each run item when it is made."""
    out = np.empty(T)
    for t in range(T):
        out[t] = -liab_cf(t)
    return out


def target0():
    """The opening amount of a run with b = 0: the tape's target (a replay), or the opening
    ratio times the liability PV."""
    return tape_target if has_tape_target else ratio * liab_pv()


def v_start():
    """A forward start (v0 > 0): the value, on this item's market at month v0 - 1, of the outer
    run's state after month v0 - 1 (cash and collateral at this market's FX, units at its
    prices): a trial's amount b scales the state by b / v_start()."""
    return v_start0
