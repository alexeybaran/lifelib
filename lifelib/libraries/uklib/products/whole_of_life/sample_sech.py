"""mx2cy's sample run for WOL_UK_SECH: the calls that type every cell.

mx2cy compiles the model's export, and it types each cell from the values this run passes
it and gets back: a cell it never calls compiles as a Python object, with a dict cache.
So the run calls every ``Projection`` cell at least once, on every point of the committed
table, keyed by ``point_id``.  The two reports and the two checks reach all but these:
``model_point`` and the five label accessors, ``cell``, ``escalation``, ``mort_basis``,
``sex`` and ``smoker``, which only a reader asks for; and ``crossover_mth``, which no
projection cell reads.  And codes of cells the reports reach: the count at ``AFT_DECR``,
the end of the month, which no cell reads, and on the underwritten cell the moratorium's
and the accidental benefit's kinds, which only the over-50s blend reads.  Those are called
here too, every timing and every kind, the claims total among them, in every month of the
frame and the month after it.  No call here raises: a raise is not traced.
"""
import sys

# The export does not raise the recursion limit as modelx does.  The chains of the
# projection, the full-cover count, the paid-up strand and the premiums paid, run one
# cell a month back to the first month on the books, so a cold call in the last month of
# the longest cover recurses through every month of it; the reports and checks below run
# in ascending t and need far less.  The limit leaves room for a cold call.
sys.setrecursionlimit(10_000)

from WOL_UK_SECH_nomx import mx_model  # noqa: E402

projection = mx_model.Projection
codes = (projection.BEF_NB, projection.BEF_DECR, projection.BEF_LAPSE,
         projection.AFT_DECR)
benefits = (projection.DEATH, projection.NON_ACC, projection.ACC, projection.PAID_UP)
kinds = (projection.DEATH, projection.DEATH_PU, projection.LAPSE, projection.ALL)
for key in mx_model.Data.model_point_table().index:
    p = projection[int(key)]
    p.result_cf()
    p.result_pols()
    p.check_pols_roll_fwd()
    p.check_truncation()
    p.model_point(), p.crossover_mth()
    p.cell(), p.escalation(), p.mort_basis(), p.sex(), p.smoker()
    for t in range(p.proj_len() + 1):
        for code in codes:
            p.pols_if_at(t, code)
        for code in benefits:
            p.benefit_pp(t, code)
        for code in kinds:
            p.claims(t, code)
