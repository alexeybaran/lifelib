"""C15: what the legs lose if they keep month indices instead of exact dates.

Re-value the oracle book with every date of every flow (payment, fixing, index start/end)
moved to the end of its month (what a month-step model with integer months would use),
keeping amounts and accrual fractions; report the change per unit against QuantLib-exact."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import datetime

import numpy as np

from xd import legbook, legkern, sched
import cases


def month_end(s):
    d = datetime.date(1899, 12, 30) + datetime.timedelta(days=int(s))
    n = datetime.date(d.year + (d.month == 12), d.month % 12 + 1, 1) - datetime.timedelta(days=1)
    return (n - datetime.date(1899, 12, 30)).days


def main():
    con = cases.contracts()
    names = list(con)
    book = legbook.prepare(list(con.values()))
    m, _ = cases.make_market(cases.T0, cases.zeros_at(cases.T0))
    _, _, pv, _ = legbook.value_risk(book, m, do_risk=False)
    a = {k: v.copy() for k, v in book.a.items()}
    for k in ("cf_pay", "cf_fix", "cf_fs", "cf_fe"):
        a[k] = np.array([month_end(x) if x else 0 for x in a[k]], dtype=np.int32)
    book.kbook = legkern.Book(a)
    # index year fraction kept; fixings looked up on the moved date (history is daily)
    _, _, pv2, _ = legbook.value_risk(book, m, do_risk=False)
    out = {}
    for p, n in enumerate(names):
        out[n] = dict(exact=pv[p], month_end=pv2[p], diff=pv2[p] - pv[p])
        print(f"{n:36s} exact {pv[p]: .10f} month-end {pv2[p]: .10f} diff {pv2[p] - pv[p]: .2e}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
