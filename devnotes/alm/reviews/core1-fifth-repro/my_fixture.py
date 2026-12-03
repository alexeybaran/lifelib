"""The authors' T=36 fixture plus reviewer variants (ids 60+), exported to rev5-scratch/model5
under the review HOME -- nothing under review is modified."""
import sys
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from almcore.portfoliolib import RunSpec, StrategySpec, MergePolicy
from model import export, universe as U
from pathlib import Path
T = F.T


def specs():
    out = F.specs()
    # M2: the same runs with the earlier target
    out[60] = RunSpec(horizon=T, strategy=StrategySpec('mandate', (('between', 'reinvest'), ('reinvest_target', 'current'))),
                      label='run 30 with reinvest_target=current')
    out[61] = RunSpec(horizon=T, strategy=StrategySpec('rule', (('between', 'reinvest'), ('reinvest_target', 'current'))),
                      label='run 29 with reinvest_target=current')
    out[62] = RunSpec(horizon=T, decision_every=6,
                      strategy=StrategySpec('mandate', (('between', 'reinvest'),)),
                      label='LP + reinvest next_decision, decisions every 6 months')
    out[63] = RunSpec(horizon=T, decision_every=6,
                      strategy=StrategySpec('mandate', (('between', 'reinvest'), ('reinvest_target', 'current'))),
                      label='LP + reinvest current, decisions every 6 months')
    out[64] = RunSpec(horizon=T, strategy=StrategySpec('mandate', (('between', 'reinvest'), ('reinvest_source', 'hybrid'), ('reinvest_target', 'current'))),
                      label='run 44 with current')
    # M3: rule kr by bonds at default otherwise (compare with run 0)
    out[65] = RunSpec(horizon=T, strategy=StrategySpec('rule', (('kr_rebalance', 'bonds'),)),
                      label='rule, kr by bonds')
    # M1: LP with clip at 70% operating cash (run 25 with clip)
    out[66] = RunSpec(horizon=T, strategy=StrategySpec('mandate', (('operating_cash', 0.70), ('relaxed_purchase_gains', 'clip'))),
                      label='run 25 with clip')
    out[67] = RunSpec(horizon=T, strategy=StrategySpec('mandate', (('relaxed_purchase_gains', 'clip'),)),
                      label='run 1 with clip')
    out[68] = RunSpec(horizon=T, strategy=StrategySpec('mandate', (('between', 'reinvest'), ('relaxed_purchase_gains', 'clip'))),
                      label='run 30 with clip')
    return out


def get():
    folder = Path('/home/user/alm_build/rev5-scratch/model5')
    pkg = 'rev5_test_model'
    from frameworks import bermuda_sba
    if not (folder / pkg).exists():
        folder.mkdir(parents=True, exist_ok=True)
        export.export(folder, T, package=pkg, specs=specs(), views_=F.views_(),
                      templates=U.template_books(T, every=6), closes=range(-1, T, 6),
                      supplier=dict(offer_months=(11, 23), cpr_beta=4.0),
                      flow_candidates=True, strategies=bermuda_sba.STRATEGIES)
    return export.load(folder, pkg)
