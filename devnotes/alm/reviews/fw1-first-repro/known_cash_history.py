"""History of the funding solve on the own known-answer case (rule, T = 11): why 27 trials.
usage: ALMCORE_PURE=1 python known_cash_history.py CORE_DIR"""
import sys
sys.path.insert(0, sys.argv[1] + '/frameworks/tests')
import fw1_fixture as F  # noqa
import numpy as np
from almcore.assetlib import books
from model import universe as U
from frameworks.bermuda import assumptions as A, model as FM, run as RUN
T, term = 11, 10
book = books.prepare([F.zcb(2025, 1, label='zcb m0')], U.conventions())
m = FM.build_model(T, configs=(A.TrialConfig(haircuts=A.dd_haircuts()),), xtol=1e-6, opening_book=book,
                   opening_weights=np.ones(1), templates=U.template_books(T, n_issuers=1),
                   liabilities='annuity', annuity=dict(amount=1000.0, decay=0.0, term=term), model_name='KCH')
try:
    res, _ = RUN.solve_paths(m, (2000,), (0,))
    r = res[2000]['sba'][0]
    print('x', r['x'], 'status', r['status'], 'trials', r['trials'], 'flags', r['flags'], 'phases', r['phases'])
    for h in r['history']:
        print(f'  b={h[0]:.9f} feasible={h[1]} residual={h[2]:+.3e} phase={h[3]}')
finally:
    m.close()
