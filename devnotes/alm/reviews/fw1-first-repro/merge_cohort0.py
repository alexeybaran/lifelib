"""Does cohort merging fold the opening cohort 0 (whose unit economics the core shares at the
path level: Path.opening_val / opening_risk / opening_R) into a per-trial merged cohort?
Small fixture of bench/small.py (T = 36, the core's 18-unit book), rule, merge threshold 1.
usage: ALMCORE_PURE=1 python merge_cohort0.py CORE_DIR"""
import sys
sys.path.insert(0, sys.argv[1])
import almcore_path  # noqa
from model import universe as U
from frameworks.bermuda import assumptions as A, model as FM
T = 36
cfg = (A.TrialConfig(name='rule/m1', merge_threshold=1, haircuts=A.dd_haircuts()),)
m = FM.build_model(T, configs=cfg, xtol=1.0, templates=U.template_books(T, every=12, n_issuers=2),
                   model_name='MERGE0')
try:
    P = m.Path[2000]
    R = P.Trial[1.2 * P.sba_b0(), 0]
    for t in (-1, 10, 11, 12, 23, 24, 35):
        q = R.qty(t)
        print(t, 'cohorts held:', sorted(q), ' shared(0):', R.shared(0) if 0 in q else 'cohort 0 not held')
finally:
    m.close()
