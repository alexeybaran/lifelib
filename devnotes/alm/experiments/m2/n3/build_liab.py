"""N3 liability build: S0a's build_cfg.py on the lite model with the asset horizon in its collect.

usage: build_liab.py FOLDER [build_cfg.py options] [-- compiler args]
As ``s0a/build_cfg.py --model lite``, with two changes, both by keyword: the model is
``dv01_sec_lite.build_model(cf_horizon=H)`` (H = $N3_HORIZON, default 600: Valuation's collect
outputs the base-curve cash flows of months 0 .. H - 1), and the small spec's curve offset ``k``
covers 0 .. H - 1 (``cashflow_at_offset(k)`` is called up to H - 1).
"""
import functools
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 's0a'))
import build_cfg  # noqa: E402
from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec_lite import (  # noqa: E402
    model as lite)

H = int(os.environ.get('N3_HORIZON', '600'))
lite.build_model = functools.partial(lite.build_model, cf_horizon=H)
_small = build_cfg.small_spec


def small_spec(model, spec):
    out = _small(model, spec)
    sizes = out['spaces']['Valuation']['cells_param_size']
    lo, hi = sizes['k']
    sizes['k'] = (lo, max(hi, H + 1))
    return out


build_cfg.small_spec = small_spec

if __name__ == '__main__':
    sys.exit(build_cfg.main())
