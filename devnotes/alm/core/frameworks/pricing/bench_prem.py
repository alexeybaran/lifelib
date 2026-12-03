"""PREM-1 numbers (live modelx, the 'short' fixture: one bond at month 35 backing a 96-month
annuity, base path 0): every target x strategy x solver, the BEL-based price.
usage: python frameworks/pricing/bench_prem.py OUT.json"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'tests'))
import fw1_fixture as F  # noqa: E402

from almcore.portfoliolib import StrategySpec  # noqa: E402
from frameworks.pricing import model as PM, targets as TG  # noqa: E402
from frameworks.bermuda import run as RUN  # noqa: E402
from model import universe as U  # noqa: E402

LEAN = (('operating_cash', 0.0), ('buffer_method', 'none'), ('ladder_buffer', -1.0))
S = dict(hold=StrategySpec('none', LEAN), rule=StrategySpec('rule', LEAN),
         lp=StrategySpec('mandate', LEAN + (('reproducibility', 'exact'),)))


def configs():
    out = []
    for st in ('hold', 'rule', 'lp'):
        for solver in ('root', 'affine'):
            out.append(PM.PricingConfig(f'{st}/npv/{solver}', S[st], solver=solver))
    out.append(PM.PricingConfig('rule/margin/root', S['rule'], target='margin'))
    out.append(PM.PricingConfig('rule/irr/root', S['rule'], target='irr'))
    return tuple(out)


def main(out):
    cf = configs()
    T, ann, book, w = F.case_book('short')
    m = PM.build_model(T, pricing=cf, sba=F.configs(), xtol=1e-4, opening_book=book,
                       opening_weights=w, templates=U.template_books(T, n_issuers=1),
                       liabilities='annuity', annuity=ann, model_name='PREM1bench')
    t0 = time.perf_counter()
    res = PM.solve(m, range(len(cf)))
    dt = time.perf_counter() - t0
    m.Path.prem_keys = ()
    o, _ = RUN.solve_paths(m, tuple(range(2000, 2009)))
    tab = RUN.bel_table(o)
    rows = [dict(name=c.name, **res[k]) for k, c in enumerate(cf)]
    d = dict(rows=rows, seconds=dt, bel=tab['bel'], binding=tab['binding'],
             bel_price_5pct=TG.bel_price(tab['bel'], 0.05))
    json.dump(d, open(out, 'w'), indent=1)
    print('| configuration | premium | status | evaluations | residual at answer |')
    print('|---|---|---|---|---|')
    for r in rows:
        print(f"| {r['name']} | {r['x']:,.6f} | {r['status']} | {r['evaluations']} | {r['fx']:.2e} |")
    print(f"BEL (FW-1, nine paths) {tab['bel']:,.4f} (path {tab['binding']}); BEL x 1.05 = "
          f"{d['bel_price_5pct']:,.4f}; liability value {rows[0]['lv0']:,.4f}; K0 {rows[0]['k0']:,.4f}")


if __name__ == '__main__':
    main(sys.argv[1])
