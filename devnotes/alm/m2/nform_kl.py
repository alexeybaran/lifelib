"""N3 form K linked: the formulas that replace N1 form K's captured liability arrays.

``nlink.build_kl`` builds N1's form K model (``nalm.build_k``, formulas ``nform_k``) without the
References ``pay_a`` and ``liab0``, deletes the Cell ``pay`` and, with ordinary modelx calls,
adds the first three Cells below to ``Run`` and sets the formulas of ``cash_pre`` and
``target`` to the last two.  ``Liab`` is a Reference of ``Run`` to the Space ``Liab``
(formulas ``nliab``).

The month Cells read the liability payment of month t as ``liab(t)``, an element of the
zero-argument Cell ``lpay()`` (a typed memoryview, held per item by the compiled model: one
call into ``Liab`` per run, then native element reads).
"""


def liab_pv():
    """The liability PV the opening book is scaled to (was the Reference ``liab0``)."""
    return Liab.pv()


def lpay():
    """Liability payments by month over the horizon (the path's array, read once per run)."""
    return Liab.pay_vec()


def liab(t):
    """Liability payment of month t, in the reporting currency (cash paid > 0)."""
    return lpay()[t]


def cash_pre(k, t):
    return cash_prev(k, t) * acc()[t * C + k] + receipts(k, t) - (liab(t) if k == REP else 0.0)


def target():
    return amounts[r] if amounts[r] > 0 else ratio * liab_pv()
