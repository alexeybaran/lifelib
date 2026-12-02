"""Many small cohorts: monthly decisions create a cohort every month (hundreds over the run);
the run time with and without merging, and by merge threshold.  Liabilities: the annuity
option (the asset / portfolio core in isolation).
usage: python bench/cohorts.py build DIR | python bench/cohorts.py run DIR R"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402

from almcore.portfoliolib import RunSpec, StrategySpec, MergePolicy  # noqa: E402
from model import export, prepare_books as pb, universe as U  # noqa: E402

T = 240
RULE = StrategySpec('rule', (('buy_names', 6), ('rest_tenor', (120, 361)), ('rebalance', False),
                             ('kr_tol_rel', 1.0e6), ('sale_mode', 'pro_rata'), ('turnover_max', 1.0)))
SPECS = {0: RunSpec(horizon=T, decision_every=1, strategy=RULE, merge=MergePolicy(), label='no merging'),
         1: RunSpec(horizon=T, decision_every=1, strategy=RULE, merge=MergePolicy(at_decisions=True),
                    label='merge every decision'),
         2: RunSpec(horizon=T, decision_every=1, strategy=RULE, merge=MergePolicy(threshold=12),
                    label='merge above 12 cohorts'),
         3: RunSpec(horizon=T, decision_every=1, strategy=RULE, merge=MergePolicy(threshold=48),
                    label='merge above 48 cohorts'),
         4: RunSpec(horizon=T, decision_every=1, strategy=RULE, merge=MergePolicy(threshold=120),
                    label='merge above 120 cohorts')}


def build(folder):
    book = pb.get_book(1000)
    tpl = pb.get_templates(T, 1, every=1)
    return export.export(folder, T, opening_book=book, opening_weights=np.ones(book.npkg),
                         templates=tpl, specs=SPECS, liabilities='annuity',
                         closes=range(-1, T), annuity=dict(amount=1500.0))


def run(folder, r):
    import runlib as RL
    RL.instrument()
    m = export.load(folder)
    ph, mem, rows, R = RL.run_phased(m, 0, r, T, decision_every=1)
    print(json.dumps(dict(run=r, label=SPECS[r].label, phases={k: v for k, v in ph.items()
                                                               if k != 'run_packages'},
                          packages=ph['run_packages'], peak_rss_mb=RL.peak_rss_mb(),
                          cohorts_max=max(x['cohorts'] for x in rows),
                          cohorts_end=rows[-1]['cohorts'], live_end=rows[-1]['live_packages'],
                          cash_end=rows[-1]['cash'], value_end=rows[-1]['value'],
                          summary=RL.summary(rows)), default=float))


if __name__ == '__main__':
    if sys.argv[1] == 'build':
        print('export s', build(sys.argv[2]))
    else:
        run(sys.argv[2], int(sys.argv[3]))
