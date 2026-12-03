"""W1 in live modelx, scaled down in time (the full 600 months in live take too long to
repeat): the same 5,000-unit book, pools and strategy over ``T`` months.  Prints one JSON line
with the time split.  usage: python bench/w1_live.py T [RUN]"""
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

import runlib as RL  # noqa: E402
import w1_build  # noqa: E402
from almcore.portfoliolib import RunSpec, StrategySpec  # noqa: E402
from model import build, prepare_books as pb  # noqa: E402


def main():
    T = int(sys.argv[1])
    r = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    book = pb.get_book(w1_build.N_OPEN)
    specs = {0: RunSpec(horizon=T, strategy=StrategySpec('rule', w1_build.W1)),
             1: RunSpec(horizon=T, strategy=StrategySpec('rule', w1_build.W1), valuation='selective')}
    RL.instrument()
    t0 = time.perf_counter()
    m = build.build_model(model_name='W1live', horizon=T, opening_book=book,
                          opening_weights=np.ones(book.npkg),
                          templates=pb.get_templates(T, w1_build.N_ISSUERS), specs=specs)
    build_s = time.perf_counter() - t0
    ph, mem, rows, R = RL.run_phased(m, 0, r, T)
    print(json.dumps(dict(pkg='live', run=r, T=T, build_s=build_s, phases=ph, mem=mem,
                          peak_rss_mb=RL.peak_rss_mb(), summary=RL.summary(rows),
                          live=[x['live_packages'] for x in rows]), default=float))


if __name__ == '__main__':
    main()
