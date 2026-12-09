"""N3: the liabilities as the asset model reads them -- formulas of the Space ``Liab`` (one path).

Imported as a Space (``new_space_from_module``) of the asset model.  The liability results are
read once per path from the liability model, one-way: the asset side never writes to it.

References (set by ``nlink``): ``src``, the liability model's ``Valuation`` Space (the compiled
``dv01_sec_lite`` with ``cf_horizon``: ``collect(-1, scen_id, -1).sum`` has ``pv``, the book's
liability PV at the valuation date on the base curve, and ``cf[k]``, the book's base-curve net
cash flow of month k after the close, company view: premiums +, benefits and expenses -) or any
object of that shape (``nlink.CapturedSource``); ``scen_id``, the ESG path; ``T``, the asset
horizon in months; ``np``.
"""


def res():
    """The liability model's collected sums on this path (base curve, valuation date)."""
    return src.collect(-1, scen_id, -1).sum


def pv():
    """The book's liability PV at the valuation date (an obligation: > 0)."""
    return res().pv


def cf(t):
    """The book's net liability cash flow of month t (company view)."""
    return res().cf[t]


def pay_vec():
    """Liability payments of months 0 .. T - 1 (cash paid: -cf(t)), one float64 array, read by
    the run's month Cells through ``Run.lpay()``."""
    out = np.empty(T)
    for t in range(T):
        out[t] = -cf(t)
    return out
