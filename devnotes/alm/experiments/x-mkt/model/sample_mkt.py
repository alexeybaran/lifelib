"""Compiler sample for the X-MKT Market variants: dv01_sec's own sample (every Cell the risk
report uses) plus the Market measures of bench_market.py."""
import runpy
import sys
from pathlib import Path

sys.setrecursionlimit(20_000)
runpy.run_path(str(Path(__file__).with_name('sample_dv01.py')), run_name='__main__')

from model import mx_model  # noqa: E402

for a, k in ((0, -1), (12, 3), (24, -1)):
    mx_model.Market[a, 1, k].df_curve(361)
    item = mx_model.Market[a, 1, k]
    if hasattr(item, 'df_table'):          # the context Market only
        item.df_table(361)
