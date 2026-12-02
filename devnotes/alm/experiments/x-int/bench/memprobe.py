"""What stays cached, per object: RSS growth of one context with its memo filled by a
valuation of the 10,000-unit book, of one UnitValues, of the R block, of one path.
usage: python bench/memprobe.py MODEL_DIR"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import almcore_path  # noqa: E402,F401
from almcore import assetlib, marketlib as mkl  # noqa: E402
from model import export, prepare_books, run as R  # noqa: E402

m = export.load(sys.argv[1], 'xint_model_cy')
book = prepare_books.get_book(10000)
S = m.Scenarios
r0 = R.rss_mb()
info, path, fix = S.set_info(), S.path(0), S.fixings(0)
r1 = R.rss_mb()
ctxs, uvs = [], []
for node in range(1, 41):
    c = mkl.make_context(info, path, node, None, 1801, fix)
    ctxs.append(c)
r2 = R.rss_mb()
for c in ctxs:
    uvs.append(assetlib.values(book, c))
r3 = R.rss_mb()
Rb = assetlib.receipts(book, fix, 0, 360)
r4 = R.rss_mb()
print(json.dumps(dict(path_and_fixings_mb=r1 - r0, context_bare_kb=1024 * (r2 - r1) / 40,
                      memo_plus_unitvalues_kb=1024 * (r3 - r2) / 40,
                      unitvalues_kb=(uvs[0].lv.nbytes + 3 * uvs[0].pv.nbytes) / 1024,
                      receipts_block_mb=r4 - r3, receipts_nbytes_mb=Rb.nbytes / 2**20,
                      memo_days=info.memo_days, curves=info.n_curves)))
