"""Where a W1 trial's time goes, by Cell (exported package: the Cells are Python methods
``_f_<cell>``, so cProfile's inclusive time per formula is the split).  One path: the first
trial fills the path's shared caches (market, liabilities, the opening book's unit values);
the second and third are profiled.  usage: python bench/profile_trial.py DIR PKG KEY PATH"""
import cProfile
import json
import pstats
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent.parent.parent
sys.path[:0] = [str(CORE), str(CORE / 'bench')]
import almcore_path  # noqa: E402
almcore_path.setup()

from frameworks.bermuda.solve import TrialSummary  # noqa: E402

# (category, Cell formula or function name); inclusive seconds.  Nested entries are parts
# of the entry above them, marked by indentation in the output.
ENTRIES = [
    ('trial (sba_trial)', '_f_sba_trial'),
    ('decisions (Run.decision: pool, unit tables, strategy, new cohort)', '_f_decision'),
    ('  pool struck (template repriced to par on the path)', '_f_pool_struck'),
    ('  pool values', '_f_pool_values'),
    ('  pool risk (values under the risk shocks)', '_f_pool_risk'),
    ('  pool stressed values (dvd)', '_f_pool_dvd'),
    ('  pool window receipts', '_f_pool_window'),
    ('  candidate unit table (cands)', '_f_cands'),
    ('  held unit tables (held: rval of every held cohort)', '_f_held'),
    ('    held cohorts risk (Run.rval)', '_f_rval'),
    ('  liability inputs (liab_kr, liab_ladder)', '_f_liab_kr'),
    ('  strategy call (Decisions.decide)', 'decide'),
    ('  new cohort (take of the pool)', '_f_new_cohort'),
    ('monthly: cohort unit values (Run.val)', '_f_val'),
    ('monthly: derivative values (Run.dval)', '_f_dval'),
    ('monthly: receipts (Run.receipts_detail)', '_f_receipts_detail'),
    ('  cohort receipts per unit (Run.cohort_R)', '_f_cohort_R'),
    ('monthly: trades applied (Run.trades)', '_f_trades'),
    ('monthly: plan incl. funding rule (Run.plan)', '_f_plan'),
    ('monthly: merging (Run.merged)', '_f_merged'),
    ('monthly: haircut rates', '_f_haircut_rates'),
    ('liabilities (Path.liab_payment)', '_f_liab_payment'),
]
LIAB = ('_m_Liabilities', 'Liabilities')


def run(folder, pkg, key, path):
    from model import export
    m = export.load(folder, pkg)
    P = m.Path[int(path)]
    L = P.sba_b0()
    t0 = time.perf_counter()
    TrialSummary.from_tuple(P.sba_trial(L, int(key)))
    first = time.perf_counter() - t0
    out = dict(pkg=pkg, key=int(key), path=int(path), first_trial_s=first, trials=[])
    for f in (0.97, 1.03):
        pr = cProfile.Profile()
        t0 = time.perf_counter()
        pr.enable()
        TrialSummary.from_tuple(P.sba_trial(L * f, int(key)))
        pr.disable()
        wall = time.perf_counter() - t0
        st = pstats.Stats(pr)
        # attribution: the time of each non-Cell function called directly by a Cell formula,
        # by (Cell, function); library calls are not recursive, so this is exact and
        # disjoint.  The Cells' own self time (+ modelx's dispatch) is the recursion's.
        pairs, liab_calls, cell_self = {}, 0, 0.0
        for (fn, line, name), (cc, nc, tt, ct, callers) in st.stats.items():
            if name.startswith('_f_'):
                cell_self += tt
                if any(x in fn for x in LIAB):
                    liab_calls += nc
                continue
            mod = ('almcore.' + fn.split('/almcore/')[-1][:-3].replace('/', '.')) \
                if '/almcore/' in fn else ('model.helpers' if fn.endswith('model/helpers.py')
                                           else ('modelx' if '/modelx/' in fn else
                                                 ('frameworks' if '/frameworks/' in fn else
                                                  'other')))
            for (cfn, cline, cname), cs in callers.items():
                if cname.startswith('_f_'):
                    pk = (cname[3:], f"{mod}.{name}")
                    pairs[pk] = pairs.get(pk, 0.0) + cs[3]
        total = sum(v[2] for v in st.stats.values())
        top = sorted(pairs.items(), key=lambda kv: -kv[1])
        out['trials'].append(dict(b=L * f, wall_s=wall, profiled_total_s=total,
                                  cell_self_s=cell_self, liability_formula_calls=liab_calls,
                                  by_cell_function=[(c, fnm, round(v, 3)) for (c, fnm), v in top
                                                    if v >= 0.01]))
    print(json.dumps(out))


if __name__ == '__main__':
    run(*sys.argv[1:5])
