"""FW-1 input fingerprint: two machines prove they ran the same inputs (the core's
``bench/fingerprint.py`` format and helpers; its ``compare`` works on these files).

  python bench/fingerprint.py run DIR PKG > fp.jsonl     # W1 framework package
  python bench/fingerprint.py compare A.jsonl B.jsonl

Items, in order: the D&D table file (bytes), every trial configuration's haircut schedules
and strategy parameters (repr, hashed), the W1 opening book and templates (the core's items),
then per SBA path: the liability payment at months 0-12 and 599, the liability value at the
opening and at the last close, the path's market context, FX and cash accumulation at months
0-12, 120 and 599, and one trial at b = the liability value at the opening (its summary but
the seconds, configuration 0)."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent.parent.parent
sys.path[:0] = [str(CORE), str(CORE / 'bench'), str(CORE / 'tests')]
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402

import fingerprint as CFP  # noqa: E402  (the core's)


def _text(model, item, text):
    print(json.dumps(dict(model=model, package='inputs', item=item,
                          sha256=hashlib.sha256(text.encode()).hexdigest()[:24],
                          sum=repr(float(len(text))), parts=1)), flush=True)


def run(folder, pkg):
    from frameworks.bermuda import assumptions as A, model as FM
    from frameworks.bermuda.solve import TrialSummary
    from model import export, prepare_books as pb
    import w1_build
    _text('fw1', 'dd_sr_unsecured.csv', (A.DATA / 'dd_sr_unsecured.csv').read_text())
    for i, c in enumerate(A.default_configs(base=w1_build.W1)):
        _text('fw1', f'config[{i}]', repr(c))
    CFP._book('fw1', 'opening_book', pb.get_book(w1_build.N_OPEN))
    tp = pb.get_templates(w1_build.T, w1_build.N_ISSUERS)
    for t in sorted(tp)[:3] + sorted(tp)[-1:]:
        CFP._book('fw1', f'templates[{t}]', tp[t])
    m = export.load(folder, pkg)
    T = int(m.Path.horizon)
    months = list(range(13)) + [120, T - 1]
    for s in range(FM.FIRST_ID, FM.FIRST_ID + FM.N_PATHS):
        P = m.Path[s]
        for t in months:
            CFP._line('fw1', pkg, f'{s}.liab_payment[{t}]', P.liab_payment(t))
            CFP._line('fw1', pkg, f'{s}.fxv[{t}]', P.fxv(t))
            CFP._line('fw1', pkg, f'{s}.acc[{t}]', P.acc(t))
            CFP._line('fw1', pkg, f'{s}.ctx[{t}]', P.ctx(t))
        CFP._line('fw1', pkg, f'{s}.liab_value[-1]', P.liab_value(-1))
        CFP._line('fw1', pkg, f'{s}.liab_value[{T - 1}]', P.liab_value(T - 1))
        if s in (FM.FIRST_ID, FM.FIRST_ID + 1):
            tr = TrialSummary.from_tuple(P.sba_trial(P.sba_b0(), 0))
            _text('fw1', f'{s}.trial[liab0, 0]', repr(tr.as_tuple()[:-1]))


if __name__ == '__main__':
    if sys.argv[1] == 'compare':
        CFP.compare(sys.argv[2], sys.argv[3])
    else:
        run(sys.argv[2], sys.argv[3])
