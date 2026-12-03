"""The authors' T=36 fixture plus reviewer variants, exported to a separate folder under the
review HOME (rev4/model41) -- nothing under review is modified."""
import sys, os
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from almcore.portfoliolib import RunSpec, StrategySpec, Position
from model import export, universe as U
from pathlib import Path


def specs():
    out = F.specs()
    ob = U.opening_book()
    fam = [c.get('family', c['type']) for c in ob.contracts]
    w = U.opening_weights() * 25000.0
    # the plain bonds and FRNs pledged (repo / collateral), the packages free
    enc = np.array([w[i] if fam[i] in ('BOND', 'FRN') else 0.0 for i in range(len(w))])
    pos = Position(books=((0, ob),), units=(w,), encumbered=(enc,))
    out[41] = RunSpec(horizon=F.T, opening=pos, strategy=StrategySpec('none'),
                      label='opening book, bonds/FRN encumbered, no trades')
    out[42] = RunSpec(horizon=F.T, opening=pos, strategy=StrategySpec('rule'),
                      label='opening book, bonds/FRN encumbered, rule')
    out[43] = RunSpec(horizon=F.T, opening=pos, strategy=StrategySpec('none', (('stresses', ('stress_up',)),)),
                      label='opening book, bonds/FRN encumbered, no trades, stress_up only')
    out[44] = RunSpec(horizon=F.T, opening=pos, strategy=StrategySpec('mandate'),
                      label='opening book, bonds/FRN encumbered, LP')
    # a large RECEIVER swap: its worst stress is stress_up, under which the packages'
    # derivative parts (asset swap's payer IRS, XCCY / FX forward short EUR) GAIN
    from almcore.assetlib import books
    for k, n in ((45, 0.5e6), (46, 1.0e6), (47, 2.0e6)):
        sw = books.prepare([U.irs('USD', U.serial(2024, 11, 15), 20, 0.040, False, 'CPTY2')],
                           U.conventions())
        p2 = Position(books=((0, ob), (-3, sw)), units=(w, np.array([n])),
                      encumbered=(enc, np.zeros(1)), cash=(('USD', 1.0e5),))
        out[k] = RunSpec(horizon=F.T, opening=p2, strategy=StrategySpec('none'),
                         label=f'book + receiver swap {n:g}, bonds/FRN encumbered, no trades')
        out[k + 10] = RunSpec(horizon=F.T, opening=p2, strategy=StrategySpec('rule'),
                              label=f'book + receiver swap {n:g}, bonds/FRN encumbered, rule')
    return out


def get():
    folder = Path('/home/user/alm_build/rev4-scratch/model41')
    pkg = 'rev4_test_model'
    from frameworks import bermuda_sba
    if not (folder / pkg).exists():
        folder.mkdir(parents=True, exist_ok=True)
        export.export(folder, F.T, package=pkg, specs=specs(), views_=F.views_(),
                      templates=U.template_books(F.T, every=6), closes=range(-1, F.T, 6),
                      supplier=dict(offer_months=(11, 23), cpr_beta=4.0),
                      flow_candidates=True, strategies=bermuda_sba.STRATEGIES)
    return export.load(folder, pkg)
