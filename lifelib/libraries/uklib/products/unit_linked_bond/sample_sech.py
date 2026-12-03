"""mx2cy's sample run for ULB_UK_SECH: the model run on its committed policies.

For every policy of the committed table it computes the three reports and the three checks, then calls the cells only a
reader asks for (``model_point`` and the label accessors ``sex``, ``lives`` and ``wd_pattern``), and, in every month of
the frame and the month after it, ``pols_if_at`` at ``AFT_DECR``, ``av_pp_at`` at ``BEF_GROWTH`` and
``av_per_segment_pp``, so that every cell is typed from the values it computes.
"""
import sys

# The export does not raise the recursion limit as modelx does (F7).  The released
# model's sample_sec.py sets 2,000 for its export; this one keeps that limit.
sys.setrecursionlimit(2_000)

from ULB_UK_SECH_nomx import mx_model  # noqa: E402

projection = mx_model.Projection
for key in mx_model.Data.model_point_table().index:
    p = projection[int(key)]
    p.result_cf()
    p.result_uf()
    p.result_pols()
    p.check_av_roll_fwd()
    p.check_pols_roll_fwd()
    p.check_unit_funding()
    p.model_point(), p.sex(), p.lives(), p.wd_pattern()
    for t in range(p.proj_len() + 1):
        p.pols_if_at(t, projection.AFT_DECR)
        p.av_pp_at(t, projection.BEF_GROWTH)
        p.av_per_segment_pp(t)
