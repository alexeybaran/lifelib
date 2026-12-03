"""mx2cy's sample run for PA_UK_SECH: the calls that type every cell.

mx2cy compiles the model's export, and it types each cell from the values this run passes
it and gets back: a cell it never calls compiles as a Python object, with a dict cache,
and the typing guard fails on it (USLIB-SEC-PLAN.md F3, C3).  So the run calls every
``Projection`` cell at least once, on every point of the committed table.  The two reports
and the four checks reach every cell but these: ``model_point`` and the five label
accessors, which only a reader asks for; the dependant's ``lives_death``, which the
last-death density replaces in every flow; ``is_payment_mth``, which value protection asks
in advance alone and no committed point with value protection pays in advance;
``next_payment_mth`` and ``mths_since_payment``, which only the proportionate payment
reads; and ``cum_annuity_pp`` at ``ALL``, which no cell reads, its total being
``cum_annuity_all``'s.  Those are called here too: the monthly ones in every month of the
frame and the month after it, and the payments to date at every key a projection reads,
from the valuation date's key to the stop rule's.  Every timing of ``pols_if_at`` and every
kind of ``claims`` are reached by the reports, and ``cum_annuity_pp``'s ``ANNUITANT`` by
value protection on the first death.  A code a cell refuses is not called, since a raise
is not traced.

The run takes the committed points alone, keyed by ``point_id``, at the shipped
References, and they leave branches untaken: semi-annual and annual payments, a dependant
older than the annuitant, value protection paid in advance, the LPI's cap and floor
binding, a ratchet whose peak the index passes, and a power, an income or a total past the
largest float.  That is enough to type every cell, because every branch of a cell returns
the one type its other branches return, a probability or an amount a float in every
branch, ``0.0`` or ``False`` outside the frame.

The labels are typed from the committed points too.  ``payment_timing()``,
``escalation_type()``, ``vp_basis()`` and ``mort_basis()`` validate their column, as
``PA_UK_S``'s do, so each returns text or raises, and compiles to ``str``.  But
``sex(life)`` returns its column as read, and the committed table holds three single-life
points, whose ``dependant_sex`` is blank: ``sex(2)`` returns NaN there, a float beside the
text of every other call, and mx2cy types ``sex`` as a Python object, the reporting cell it
is.
"""
import sys

# The export does not raise the recursion limit as modelx does (F7).  The payments to
# date, the survival and the income run as one chain a month, so a cold call in the last
# month of the longest frame the caches hold, 1,392 months from the start date, 120 months
# on, recurses through every month before it.  The reports and checks below run in
# ascending t, so the build itself needs little; the limit is the released sample's margin
# raised for the unblocked chains, 12,000.
sys.setrecursionlimit(12_000)

from PA_UK_SECH_nomx import mx_model  # noqa: E402

projection = mx_model.Projection
for key in mx_model.Data.model_point_table().index:
    p = projection[int(key)]
    p.result_cf()
    p.result_pols()
    p.check_lives_roll_fwd()
    p.check_payment_factor()
    p.check_guarantee_xor()
    p.check_vp_bound()
    p.model_point(), p.sex(1), p.sex(2)
    p.payment_timing(), p.escalation_type(), p.vp_basis(), p.mort_basis()
    end = p.proj_len()
    for t in range(end + 1):
        p.is_payment_mth(t)
        p.next_payment_mth(t)
        p.mths_since_payment(t)
        p.lives_death(t, 1)
        p.lives_death(t, 2)
    for k in range(max(p.duration_mth_init(), 0), p.duration_mth(end) + 1):
        p.cum_annuity_pp(k, projection.ALL)
