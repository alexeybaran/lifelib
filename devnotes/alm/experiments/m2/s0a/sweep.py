"""S0a proof sweep: evaluate every Cell of the DV01 items a configuration keeps, on the direct route.

usage: sweep.py BUILD [--input DIR] [--months -1] [--shocks -1,0] [--kind cy|py]
                [--actual-to 24] --json OUT

For each policy i, month m and shock s: every Cell of ``Valuation[m, i, 1, s]``; for each
policy, ``Actual[i, 1]``'s Cells for t up to ``--actual-to`` (if the build has Actual); and
``Market(m + 1, 1, s)``'s ``price`` and ``rate``.  A Cell's arguments are enumerated from its
parameter names (read from the exported ``model/_mx_classes.py``): t over [t_entry, proj_len],
k over [0, remaining_months + 1], timing 0..7, kind 0..4, name 0..1, y over the policy years
of [t_entry, proj_len - 1],
a over the attained ages, month and valuation_month m.  Each value is written as float.hex or
repr (an exception as its type name), and the JSON holds, per item and Cell, the number of
values and the sha256 of their sequence; ``--detail`` also keeps the values.
"""
import argparse
import ast
import hashlib
import importlib
import json
import sys
import threading
from pathlib import Path

sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)

TABLES = ('model_point_table', 'mort_table', 'surr_charge_table', 'surr_charge_age_cap_table',
          'rate_scenario', 'withdrawal_table', 'mva_factor_table')


def signatures(folder):
    tree = ast.parse((folder / 'model' / '_mx_classes.py').read_text())
    out = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name.startswith('_c_'):
            cells = {}
            for f in node.body:
                if isinstance(f, ast.FunctionDef) and f.name.startswith('_f_'):
                    cells[f.name[3:]] = [a.arg for a in f.args.args[1:]]
            out[node.name[3:]] = cells
    return out


def rep(x):
    if isinstance(x, float):
        return x.hex()
    if isinstance(x, (range, tuple, list)):
        return repr(type(x).__name__) + '[' + ','.join(rep(v) for v in x) + ']'
    if isinstance(x, dict):
        return '{' + ','.join(f'{k!r}:{rep(v)}' for k, v in x.items()) + '}'
    if type(x).__module__.startswith('numpy'):
        try:
            return 'np' + repr(x.tolist())
        except Exception:
            pass
    if isinstance(x, (int, bool, str, type(None))):
        return repr(x)
    return '<' + type(x).__name__ + '>'


def call(f, args):
    try:
        return rep(f(*args))
    except Exception as e:  # noqa: BLE001
        return 'ERR:' + type(e).__name__


def domains(item, params, m, t_hi_override=None):
    t_lo = item.t_entry()
    t_hi = item.proj_len() if t_hi_override is None else t_hi_override
    # the contract's policy years over [t_lo, t_hi - 1] (y outside them is outside the contract)
    years = range(int(item.policy_year(t_lo)), int(item.policy_year(max(t_lo, t_hi - 1))) + 1)
    ages = range(int(item.age_at_entry()), 100)
    dom = {'t': range(t_lo, t_hi + 1), 'timing': range(8), 'kind': range(5), 'name': range(2),
           'y': years, 'a': ages, 'month': (m,), 'valuation_month': (m,)}
    if 'k' in params:
        dom['k'] = range(0, item.remaining_months() + 1)
    return dom


def sweep_cells(item, cells, m, detail, out, prefix, t_hi=None):
    for name, params in sorted(cells.items()):
        f = getattr(item, name, None)
        if f is None or not callable(f):
            continue
        dom = domains(item, params, m, t_hi)
        if any(p not in dom for p in params):
            out[prefix + name] = {'skipped': params}
            continue
        argsets = [()]
        for p in params:
            argsets = [a + (v,) for a in argsets for v in dom[p]]
        vals = [call(f, a) for a in argsets]
        rec = {'n': len(vals), 'sha': hashlib.sha256('\n'.join(vals).encode()).hexdigest()}
        if detail:
            rec['values'] = vals
            rec['args'] = [list(a) for a in argsets]
        out[prefix + name] = rec


def main(a, result):
    folder = Path(a.build).resolve()
    sys.path.insert(0, str(folder))
    pkg = 'model_cy' if a.kind == 'cy' else 'model'
    model = importlib.import_module(pkg).mx_model
    model.path = Path(a.input or folder).resolve() / 'model'
    for t in (*TABLES, 'shock_key_months'):
        getattr(model.Data, t)()
    model.ESG.param_table()
    model.ESG.curve_knots()
    sig = signatures(folder)
    months = [int(x) for x in a.months.split(',')]
    shocks = [int(x) for x in a.shocks.split(',')]
    val = model.Valuation
    has_actual = 'Actual' in sig
    out = {}
    skip = {'point_indices', 'collect_outputs', 'market'} | set(a.skip.split(',') if a.skip else ())
    vcells = {k: v for k, v in sig['Valuation'].items() if k not in skip}
    for i in val.point_indices():
        for m in months:
            for s in shocks:
                item = val[m, i, 1, s]
                sweep_cells(item, vcells, m, a.detail, out, f'V[{m},{i},1,{s}].')
                del item, val[m, i, 1, s]
        if has_actual:
            acells = {k: v for k, v in sig['Actual'].items() if k not in skip}
            item = model.Actual[i, 1]
            sweep_cells(item, acells, -1, a.detail, out, f'A[{i},1].',
                        t_hi=min(a.actual_to, item.proj_len()))
            del item, model.Actual[i, 1]
    for m in months:
        for s in shocks:
            mk = model.Market(m + 1, 1, s)
            hi = int(model.Data.book_projection_end()) + 1
            vals = [call(mk.price, (x,)) for x in range(m + 1, hi + 61)]
            out[f'M[{m + 1},1,{s}].price'] = {'n': len(vals), 'sha': hashlib.sha256(
                '\n'.join(vals).encode()).hexdigest()}
            vals = [call(mk.rate, (ten, fwd)) for ten in (12, 60) for fwd in range(0, hi)]
            out[f'M[{m + 1},1,{s}].rate'] = {'n': len(vals), 'sha': hashlib.sha256(
                '\n'.join(vals).encode()).hexdigest()}
    result['cells'] = out
    result['policies'] = len(val.point_indices())


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('build')
    p.add_argument('--input')
    p.add_argument('--months', default='-1')
    p.add_argument('--shocks', default='-1,0')
    p.add_argument('--kind', default='cy')
    p.add_argument('--actual-to', type=int, default=24)
    p.add_argument('--skip', default='')
    p.add_argument('--detail', action='store_true')
    p.add_argument('--json', required=True)
    args = p.parse_args()
    result = {}
    th = threading.Thread(target=main, args=(args, result))
    th.start()
    th.join()
    if 'cells' not in result:
        sys.exit('sweep failed')
    Path(args.json).write_text(json.dumps(result, indent=0, sort_keys=True))
    print(len(result['cells']), 'item-cells swept;', result['policies'], 'policies')
