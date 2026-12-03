"""W1 trading lines with HiGHS's ``random_seed`` set (the mandate's LP runs single-threaded with
seed 0; a seed changes only the pivoting path, so a plan that moves with it sits on a tie
between equal-cost optima): ``python bench/w1_seed.py SEED MODEL_DIR PACKAGE RUN [RUN ...]``
prints ``bench/w1_trading.py``'s lines.  ``python bench/w1_seed.py export-exact DIR`` exports
W1 run 11 and run 15 = run 11 with ``reproducibility='exact'`` (cold solves).  Fifth review:
the orchestrator's rerun of W1 run 11 ('decision' source) differed from REPORT's."""
import runpy
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import almcore_path  # noqa: E402
almcore_path.setup()


def main():
    if sys.argv[1] == 'export-exact':
        import w1_build as W
        from model import export
        from almcore.portfoliolib import StrategySpec
        kw = W.kw()
        sp = kw['specs'][11]
        kw['specs'] = {11: sp, 15: replace(sp, strategy=StrategySpec(
            'mandate', sp.strategy.params + (('reproducibility', 'exact'),)),
            label='W1 run 11, reproducibility exact')}
        print('export s', export.export(sys.argv[2], W.T, **kw))
        return
    import almcore.mandate.lp as L
    L.DEFAULT_OPTIONS['random_seed'] = int(sys.argv[1])
    sys.argv = [str(HERE / 'w1_trading.py')] + sys.argv[2:]
    runpy.run_path(str(HERE / 'w1_trading.py'), run_name='__main__')


if __name__ == '__main__':
    main()
