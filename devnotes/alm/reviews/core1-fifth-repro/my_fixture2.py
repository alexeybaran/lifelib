"""Reviewer variants of run 45 (funding after a decision sells asset swaps; a receiver swap of
varying size moves the worst stress) to attack the 3-pass funding loop.  Exported to model5b."""
import sys
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from almcore.portfoliolib import RunSpec, StrategySpec, Position
from almcore.assetlib import books as _bk
from model import export, universe as U
from pathlib import Path
T = F.T


def specs():
    out = {}
    ob = U.opening_book()
    asw = np.array([c.get('family') == 'ASSET_SWAP' for c in ob.contracts], float)
    fam = np.array([c.get('family', c['type']) for c in ob.contracts])
    k = 70
    for payer in (False, True):
        sw = _bk.prepare([U.irs('USD', U.serial(2024, 11, 15), 10, 0.040, payer, 'CPTY1')], U.conventions())
        for n in (0.3e6, 0.8e6, 1.5e6, 3.0e6):
            for oc in (0.5, 0.8):
                out[k] = RunSpec(horizon=T, opening=Position(books=((0, ob), (-3, sw)),
                                                             units=(U.opening_weights() * asw * 4.0e5, np.array([n])),
                                                             cash=(('USD', 2.0e5),)),
                                 strategy=StrategySpec('none', (('operating_cash', oc),)),
                                 label=f'asset swaps + {"payer" if payer else "receiver"} {n:g}, operating cash {oc}')
                k += 1
    # the same with the whole opening book (bonds and packages) and a rule decision
    for payer in (False, True):
        sw = _bk.prepare([U.irs('USD', U.serial(2024, 11, 15), 10, 0.040, payer, 'CPTY1')], U.conventions())
        for oc in (0.3, 0.6):
            out[k] = RunSpec(horizon=T, opening=Position(books=((0, ob), (-3, sw)),
                                                         units=(U.opening_weights() * 25000.0, np.array([1.5e6])),
                                                         cash=(('USD', 1.0e5),)),
                             strategy=StrategySpec('rule', (('operating_cash', oc),)),
                             label=f'book + {"payer" if payer else "receiver"} 1.5e6, rule, operating cash {oc}')
            k += 1
    return out


def get():
    folder = Path('/home/user/alm_build/rev5-scratch/model5b')
    pkg = 'rev5b_test_model'
    from frameworks import bermuda_sba
    if not (folder / pkg).exists():
        folder.mkdir(parents=True, exist_ok=True)
        export.export(folder, T, package=pkg, specs=specs(), views_=F.views_(),
                      templates=U.template_books(T, every=6), closes=range(-1, T, 6),
                      supplier=dict(offer_months=(11, 23), cpr_beta=4.0),
                      flow_candidates=True, strategies=bermuda_sba.STRATEGIES)
    return export.load(folder, pkg)
