"""mx2cy's sample run for MYGA_US_SECR_E2M: the maintainer's ``sample_sec.py`` (MYGA_US_SEC, d9788b0)
for the readable in-force text.

The same calls on the same points: the three reports and the two checks on every committed point; the cells only a
reader asks for (``model_point`` and the ten label accessors); the engine cells at one argument each; and in every
month of the frame and the month after it ``tax_basis_pp``, ``gp_end``, ``av_pp_at`` at ``EOM``, ``av_at`` at
``BEF_WD`` and ``claims_over_av`` at every kind and ``ALL`` (``sample_sec.py`` gives the reasons). Three differences,
all from the text it runs:

- ``Projection`` is keyed by ``point_id``, as the text before the compile step is, so each point is taken by its
  ``point_id``, the table's index, and there is no code-only ``point_id()`` cell to call;
- the timing and kind arguments are the members of the model's own ``enums.py`` (a model module, ``Projection.enums``);
- the second instance of ``sample_sec.py``, which types the ten label accessors as Python objects from a copy of
  the first point with its free labels blank and its three keys the number 1, is not run. Run on this text it makes
  mx2cy leave the per-step reads of ``wd_scheduled_pp`` on pandas ("column 'wd_schedule_id' is not in every traced
  frame"), where the compile step reads an array. So the accessors are typed from the committed points' text, and
  a book whose ``sex``, ``scenario_id`` or ``wd_schedule_id`` is a number, or whose free labels are blank, is not
  read by the compiled model as modelx reads it (REPORT.md, the ledger).
"""
import sys

# The export does not raise the recursion limit as modelx does (F7).  The deepest call the
# contract allows, a cold net_cf in the last month of the longest frame, issue age 0,
# issued now or 120 months on, needs a limit of 2,444 in the export, and the reports
# below, which run in ascending t, need 128, the export's import among the frames they
# run under (54 once the import has returned; measured at M20).  So the build itself needs
# 128, and the rest is margin for an edit that calls a cell cold.  The limit is four times
# the first, rounded up to the thousand, 10,000, which a test holds to this comment.
sys.setrecursionlimit(10_000)

from MYGA_US_SECR_E2M_nomx import mx_model  # noqa: E402

LABELS = ("policy_id", "sex", "tax_status", "mgsv_wd_convention", "renewal_architecture",
          "free_wd_rule", "mva_family", "mva_cap_rule", "scenario_id", "wd_schedule_id")

projection = mx_model.Projection
Kind, AvTiming = projection.enums.Kind, projection.enums.AvTiming
kinds = (Kind.DEATH, Kind.LAPSE, Kind.ANNUITIZATION, Kind.MATURITY, Kind.ALL)
for key in mx_model.Data.model_point_table().index:
    p = projection[int(key)]
    p.result_cf()
    p.result_pols()
    p.result_av()
    p.check_av_roll_fwd()
    p.check_pols_roll_fwd()
    p.model_point()
    for label in LABELS:
        getattr(p, label)()
    p.mgsv_rate_statutory(0.02), p.mgsv_rate_is_compliant(0.02)
    p.mva_ref_term_years(985 / 365.25)
    for t in range(p.proj_len() + 1):
        p.tax_basis_pp(t)
        p.gp_end(t)
        p.av_pp_at(t, AvTiming.EOM)
        p.av_at(t, AvTiming.BEF_WD)
        for kind in kinds:
            p.claims_over_av(t, kind)
