"""One private VA modelx session per process. Line-delimited JSON commands."""
import hashlib
import json
import math
import os
import resource
import sys

from run import STUDY, e, live, mx, np

book = STUDY / 'round2/va-inputs'
schema = e.read(book / 'results.json')
if os.getenv("POC7_CSV_ROOT"):
    sys.path.insert(0,str(STUDY/"platform-choice/poc7"))
    from csv_inputs import load
    ids = load("va")["point_id"].tolist()
else:
    ids = np.fromfile(book / "data/point_id.bin", "<i8").tolist()
model = mx.new_model()
p = live(model, book, 'amount2-2', ids.index(6))
base = p.expenses.formula.source


def fingerprint():
    return hashlib.sha256(json.dumps([
        {k: c.formula.source for k, c in p.cells.items()}, p.phi_glwb_curr
    ], sort_keys=True).encode()).hexdigest()


def series():
    return [p.net_cf(t) if t < p.proj_len() else 0. for t in range(schema['T'])]


def edit(op, value):
    if op == 'lag':
        if type(value) is not int or not 1 <= value <= 120:
            raise TypeError('lag must be an integer month in 1..120')
        p.expenses.formula = base.replace('t - 2', f't - {value}').replace('t >= 2', f't >= {value}')
    else:
        if type(value) is not float or not math.isfinite(value) or not 0 <= value <= 1:
            raise TypeError('expected float rate in [0,1]')
        if op == 'rate':
            p.fee_by_amount.formula = f'def fee_by_amount(x: float) -> float:\n    return {value} * x'
        else:
            p.phi_glwb_curr = value


digest = fingerprint()
for line in sys.stdin:
    reply = dict(session=os.getpid(), error=None)
    try:
        req = json.loads(line)
        op = req['op']
        if op in ('lag', 'rate', 'assumption'):
            edit(op, req['value'])
            digest = fingerprint()
            reply.update(retained={k: len(p.cells[k]) for k in ('premiums', 'expenses', 'net_cf')})
        elif op == 'series':
            reply.update(series=series())
        elif op in ('portfolio','pause_portfolio'):
            try:
                rows = []
                for i in range(len(ids)):
                    p.idx = i
                    rows.append((p.point_id(), series()))
                    if op == 'pause_portfolio' and i == 0:
                        print(json.dumps(dict(session=os.getpid(), revision=digest,
                                              completed=1, pending=True)),flush=True)
                        if sys.stdin.readline().strip() != 'continue':
                            raise InterruptedError('cancelled')
                reply.update(rows=rows)
            finally:
                p.idx = ids.index(6)
        elif op == 'trace':
            reply.update(premium=p.premiums(0), fee=p.fee_by_amount(p.premiums(0)),
                         expense=p.expenses(2), sources={k: p.cells[k].formula.source for k in
                         ('net_cf', 'expenses', 'fee_by_amount', 'premiums', 'premium_pp')})
        elif op != 'query':
            raise ValueError(op)
        reply.update(id=p.point_id(), net=p.net_cf(2), memo=len(p.net_cf))
    except Exception as exc:
        reply['error'] = str(exc)
    reply.update(revision=digest, peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(reply, allow_nan=False), flush=True)
model.close()
