"""mx2cy's sample run for MYGA_US_SECH: the maintainer's ``sample_sec.py`` (MYGA_US_SEC, d9788b0), two changes.

The model's name, and its second instance is not run: the one that types the ten label accessors as Python objects
from a copy of the first point with its free labels blank and its three keys the number 1. Run on this text it makes
mx2cy leave the per-policy reads ``model_point()["x"]`` on pandas ("column ... is not in every traced frame"), where
``sample_sec.py``'s text reads ``Data`` vectors. So the ten accessors are typed from the committed points' text, and a
book with a numeric ``sex``, ``scenario_id`` or ``wd_schedule_id``, or blank free labels, is not read by the compiled
model as modelx reads it (REPORT.md, "SECH"). Everything else is ``sample_sec.py``'s.
"""
import pathlib
import sys
import tempfile

# The export does not raise the recursion limit as modelx does (F7).  The deepest call the
# contract allows, a cold net_cf in the last month of the longest frame, issue age 0,
# issued now or 120 months on, needs a limit of 2,444 in the export, and the reports
# below, which run in ascending t, need 128, the export's import among the frames they
# run under (54 once the import has returned; measured at M20).  So the build itself needs
# 128, and the rest is margin for an edit that calls a cell cold.  The limit is four times
# the first, rounded up to the thousand, 10,000, which a test holds to this comment.
sys.setrecursionlimit(10_000)

import pandas as pd  # noqa: E402

from MYGA_US_SECH_nomx import mx_model  # noqa: E402

LABELS = ("policy_id", "sex", "tax_status", "mgsv_wd_convention", "renewal_architecture",
          "free_wd_rule", "mva_family", "mva_cap_rule", "scenario_id", "wd_schedule_id")
KEYS = ("sex", "scenario_id", "wd_schedule_id")

projection = mx_model.Projection
kinds = (projection.DEATH, projection.LAPSE, projection.ANNUITIZATION,
         projection.MATURITY, projection.ALL)
for idx in range(len(mx_model.Data.model_point_table())):
    p = projection[idx]
    p.result_cf()
    p.result_pols()
    p.result_av()
    p.check_av_roll_fwd()
    p.check_pols_roll_fwd()
    p.model_point(), p.point_id()
    for label in LABELS:
        getattr(p, label)()
    p.mgsv_rate_statutory(0.02), p.mgsv_rate_is_compliant(0.02)
    p.mva_ref_term_years(985 / 365.25)
    for t in range(p.proj_len() + 1):
        p.tax_basis_pp(t)
        p.gp_end(t)
        p.av_pp_at(t, projection.EOM)
        p.av_at(t, projection.BEF_WD)
        for kind in kinds:
            p.claims_over_av(t, kind)
