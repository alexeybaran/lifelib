"""Private P6 builds. Both paths consume the queried Projection."""
import ast
import difflib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

import modelx as mx
import numpy as np

STUDY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(STUDY / 'end-to-end-trial/py'))
sys.path.insert(0, str(STUDY / 'gpu-pilot'))
from looptool.model import Folder
from compiler import annual_split, e, fn, lower, product, revision, save, strict_types, typed
from oracle import Model


def authored(case, original):
    case = {'new4-3':'new4-2', 'distinct-new1-3':'new1-2'}.get(case, case)
    case = 'ulsg-base' if case == 'S-alt' else case.removesuffix('-alt')
    if case == 'ulsg-base' or case.startswith('S-'):
        if case == 'S-fee':
            return {'expenses': original['expenses'].rstrip() + ' + grace_fee(t)',
                    'grace_fee': 'def grace_fee(t: int) -> float: return pols_if(t) / 8.0 if grace_mth(t) > 0 else 0.0'}, {}
        return {}, {'S-grace': {'grace_months': 3}, 'S-tax': {'premium_tax_rate': 1/64}}.get(case, {})
    if case in ('V-guard-year', 'V-current-fee'):
        changes, refs = revision('current' if case == 'V-current-fee' else 'base')
        if case == 'V-guard-year':
            changes['expenses'] += ' + activity_fee(t)'
            changes['activity_fee'] = """def activity_fee(t: int) -> float:
    if not is_anniv(t) or policy_year(t) == 1:
        return 1.0 if is_wd_year(t) else 0.0
    return 0.0"""
        else:
            changes['expenses'] += ' + (1.0 if is_wd_year(t) else 0.0)'
        return changes, refs
    if case.startswith('V-elif'):
        case = 'regression-' + ('threshold' if 'threshold' in case else 'guard') + '-elif-2'
    if case in ('new1-2','new2-2','new3-2','new4-2'):
        changes, refs = revision('amount2' if case == 'new2-2' else 'base')
        if case == 'new2-2':
            changes['fee_by_amount'] = 'def fee_by_amount(x: float) -> float: return 0.03*x if 0.0 < x and x < 20000.0 else 0.02*x'
        else:
            changes['expenses'] += ' + ' + {
                'new1-2': '(0.0175 * premiums(t - 5) if t >= 5 else 0.0)',
                'new3-2': '(0.0125 * premiums(t - 13) if t >= 13 else 0.0)',
                'new4-2': '(pols_if(t) / 8.0 if subaccount_count() == 3 and duration_mth(t) == 24 else 0.0)'
            }[case]
        return changes, refs
    if case.startswith(('myga-', 'M-', 'V-')) and case not in (
            'myga-base', 'myga-transfer', 'M-forward', 'M-reverse', 'M-cycle',
            'V-upstream', 'V-start', 'V-invalid'):
        raise ValueError(f'Unsupported revision {case}')
    if case.startswith('regression-'):
        changes, refs = revision('base')
        family = case.removesuffix('-alternate')
        if family == 'regression-annual-2':
            changes['expenses'] += ' + (1.0 if is_wd_year(t) else 0.0)'
        elif family in ('regression-guard-2', 'regression-guard-elif-2', 'regression-threshold-elif-2', 'regression-threshold-2'):
            changes['expenses'] += ' + fee_helper(t)'
            changes['fee_helper'] = 'def fee_helper(t: int) -> float: return partial_fee(t) if t >= 2 else 0.0'
            keyword = 'elif' if 'elif' in family else 'if'
            test = 't == 2' + (' and premiums(t - 2) > 125000.0' if 'threshold' in family else '')
            changes['partial_fee'] = f"""def partial_fee(t: int) -> float:
    if t < 2:
        raise ValueError("outside fee domain")
    {keyword} {test}:
        return 0.02 * premiums(t - 2)
    return 0.01 * premiums(t - 2)
"""
        else:
            raise ValueError(case)
        return changes, refs
    if case == 'U2':
        changes, refs = revision('amount2')
        changes['fee_by_amount'] = 'def fee_by_amount(x: float) -> float: return 0.01375*x + (0.625 if x > 0 else 0.0)'
        return changes, refs
    if case == 'U1':
        return {'expenses': original['expenses'].rstrip() +
                ' + (0.015625 * commissions(t-3) if t >= 4 else 0.0)'}, {}
    if case.startswith('myga-') or case.startswith('M-'):
        changes, _ = product(case, original)
        if case in ('M-forward', 'M-cycle'):
            changes['commissions'] = ast.unparse(fn(original['commissions'])) + ' + 0.01 * expenses(t)'
        if case in ('M-reverse', 'M-cycle'):
            changes['expenses'] = original['expenses'].rstrip() + ' + 0.01 * commissions(t)'
        return changes, {}
    changes, refs = revision('amount2' if case.startswith('V-') else case.removesuffix('-2'))
    if case == 'V-upstream':
        changes['premiums'] = original['premiums'].rstrip() + ' * 1.01'
    if case == 'V-invalid':
        changes['expenses'] = changes['expenses'].replace('if t >= 2', 'if t >= 1')
    if case == 'V-start':
        changes['expenses'] = changes['expenses'].replace('if t >= 2', 'if t >= 3')
    return changes, refs


def live(model, book, case, idx=0):
    if os.getenv("POC7_CSV_ROOT"):
        sys.path.insert(0,str(STUDY/"platform-choice/poc7"))
        from csv_worker import read_projection
        raw = read_projection(book, case)
    else:
        raw = Model(book, book, False)
    base = model.new_space('Projection', refs=dict(raw.refs, data=raw.data, idx=idx))
    original = e.read(book / 'formulas.json')['Projection']
    changes, refs = authored(case, original)
    for k, s in original.items():
        base.new_cells(k, s)
    p = model.new_space('Effective', bases=base, refs=refs)
    for k, s in changes.items():
        if k in p.cells:
            p.cells[k].formula = s
        else:
            p.new_cells(k, s)
    return p


def check_cycles(cells):
    # Use the same literal folding and termination rules as the monthly
    # compiler. A policy-dependent branch can still close a same-tick cycle.
    from graphlib import TopologicalSorter
    graph = TopologicalSorter()
    for name, source in cells.items():
        tree = fn(source)
        if [a.arg for a in tree.args.args] == ['t']:
            tree.body = Folder({}, {}, {'t'}).fold_block(tree.body)
            graph.add(name, *(node.func.id for node in ast.walk(tree)
                              if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                              and [ast.unparse(a) for a in node.args] == ['t']))
    graph.prepare()


def capture(p, stage, artifacts):
    formulas = e.read(stage / 'formulas.json')
    original = formulas['Projection']
    cells = {k: v.formula.source for k, v in p.cells.items()}
    if not original.keys() <= cells.keys():
        raise ValueError('missing inherited Cell')
    refs = e.read(stage / 'refs.json')
    for k, spec in refs['refs'].items():
        value = getattr(p, k)
        if spec['kind'] == 'float':
            value = float.hex(value)
        spec['value'] = value
    save(stage / 'refs.json', refs)
    save(artifacts / 'effective.json', dict(cells=cells, refs=refs))
    with (artifacts / 'edit.diff').open('w') as stream:
        for k, s in cells.items():
            stream.writelines(difflib.unified_diff(
                (original.get(k, '').rstrip()+'\n').splitlines(True),
                (s.rstrip()+'\n').splitlines(True), 'Projection/'+k, 'Effective/'+k))
    check_cycles(cells)
    for k, s in cells.items():
        if s == original.get(k):
            continue
        for cond in ast.walk(fn(s)):
            if not isinstance(cond, ast.IfExp):
                continue
            match cond.test:
                case ast.Compare(ast.Name('t'), [ast.GtE()], [ast.Constant(start)]):
                    for call in ast.walk(cond.body):
                        match call:
                            case ast.Call(ast.Name(target), [ast.BinOp(ast.Name('t'), ast.Sub(), ast.Constant(lag))]):
                                if target in cells and start < lag:
                                    raise ValueError(f'{k}:{call.lineno} negative history read in {target} at {start}')

    formulas['Projection'] = cells
    save(stage / 'formulas.json', formulas)
    return cells, original


def project(p, schema, labels, dest):
    n, h = schema['points'], schema['T']
    out = np.zeros((n, len(schema['quantities']), h), '<f8')
    decisions = np.zeros((n, len(labels), h), '<i8')
    ids = np.empty(n, '<i8')
    calls = [(schema.get('calls') or {}).get(k, [k]) for k in schema['quantities']]
    roots = [(p.cells[k], tuple(getattr(p, a, a) if isinstance(a, str) else a for a in args)) for k, *args in calls]
    discrete = [p.cells[k] for k in labels]
    for i in range(n):
        p.idx = i
        ids[i] = p.point_id()
        length = p.proj_len()
        if not 0 <= length <= h or ('proj_len' in schema and length != schema['proj_len'][i]):
            raise ValueError(('horizon', i, length))
        for t in range(length):
            for j, (cell, args) in enumerate(roots):
                out[i, j, t] = cell(t, *args)
            for j, cell in enumerate(discrete):
                decisions[i, j, t] = cell(t)
    for name, data in zip(('values', 'discrete', 'ids'), (out, decisions, ids)):
        data.tofile(dest / (name + '.bin'))


def identity(folder, product):
    return {file: e.digest(folder / file)
            for file in ('effective.json', 'pilot', product + '.json', 'model.h')}


def verify_identity(folder, product):
    if identity(folder, product) != e.read(folder / 'identity.json'):
        raise ValueError('stale worker, source or schedule')


def run(case, mode, dest):
    artifacts = dest.parent / 'artifacts'
    artifacts.mkdir(parents=True, exist_ok=True)
    dest.mkdir(exist_ok=True)
    stage = Path(tempfile.mkdtemp(dir=dest.parent))
    name = 'myga' if case == 'U1' or case.startswith(('myga-', 'M-')) else 'va'
    if case.startswith(('ulsg-', 'S-')):
        name = 'ulsg'
    cfg, book, schema = e.stage(stage, name, 'base')
    if case.endswith('-alternate'):
        book = Path(os.environ['POC5_BOOKS']) / (case.split('-')[1] + '-alternate')
    if os.getenv('P7_BOOK'):
        book = Path(os.environ['P7_BOOK'])
        schema = e.read(book / 'results.json')
    if name == 'va':
        sys.path.insert(0,str(STUDY/'platform-choice/poc7'))
        from bookcheck import positions
        if not os.getenv("POC7_CSV_ROOT"):
            positions(book)
    model = mx.new_model()
    p = live(model, book, case)
    if os.getenv("POC7_CSV_ROOT"):
        schema["points"] = len(p.data.point_id().a)
        schema.pop("proj_len", None)
    cells, original = capture(p, stage, artifacts)
    if name == 'va':
        selected = {k: s for k, s in cells.items() if k in lower.ROOTS or k not in original}
        # Annual diagnostic is the running prefix, not year-close truth.
        predicate = fn(cells['is_wd_year'])
        prefix = e.read(stage / 'adjustments.json')['cells']['wd_in_year']
        if not any(isinstance(stmt, ast.For) for stmt in predicate.body):
            prefix = 'def wd_in_year(t): return is_wd_year(t)'
        p.new_cells('wd_in_year', prefix)
        schema['quantities'].extend(lower.EXTRA)
        schema['calls'].update({k: [k] for k in lower.EXTRA})
    if name == 'ulsg':
        p.new_cells('grace_expired', 'def grace_expired(t): return grace_months <= grace_mth(t)')
    first = p.net_cf(2)
    before = len(p.net_cf)
    if first != p.net_cf(2) or len(p.net_cf) != before:
        raise ValueError('inconsistent memoized answer')
    save(artifacts / 'query.json', dict(net=first, entries=before, untouched=[
        k for k, c in p.cells.items() if not len(c)]))
    labels = e.RULES['discrete'][name]
    if mode == 'recursive':
        project(p, schema, labels, dest)
    elif mode == 'cpu':
        if name == 'va':
            # prepare checks ownership against pre-helper names.
            raw = e.read(stage / 'formulas.json')
            raw['Projection'] = {k: cells[k] for k in original}
            save(stage / 'formulas.json', raw)
            if not os.environ.get('P6_BASELINE'):
                from normalize import normalize
                selected = normalize(selected)
            lower.prepare(stage, annual_split(selected))
        else:
            typed(stage)
        strict_types(stage)
        if case.endswith('-alternate') or os.getenv('P7_REUSE'):
            previous = dest.parents[2] / os.getenv('P7_REUSE', case.removesuffix('-alternate')) / 'cpu/artifacts'
            if (previous / 'effective.json').read_bytes() != (artifacts / 'effective.json').read_bytes():
                raise ValueError('incompatible source for second book')
            verify_identity(previous, name)
            binary = previous / 'pilot'
            plan = previous / f'{name}.json'
            save(artifacts / 'build.json', dict(reused=e.digest(binary)))
        else:
            if os.environ.get('P6_RELEASE') == '1':
                e.RULES['compiler_flags'] = '-ffp-contract=off'
            if os.getenv("POC7_CSV_ROOT"):
                from csv_cpp import stage as stage_csv
                csv_receipt = stage_csv(stage, name)
                save(artifacts / "csv.json", csv_receipt)
            save(artifacts / 'build.json', e.build(stage, name))
            binary = stage / f'cpp/build/{name}/f64/bin/pilot'
            plan = stage / f'schedule/{name}.json'
        if [x['name'] for x in e.read(plan)['month']['cells'] if x['type'] != 'f64'] != labels:
            raise ValueError('wrong decisions')
        for path in (binary, plan, binary.parent / 'model.h'):
            shutil.copy(path, artifacts)
        if case.endswith('-alternate') or os.getenv('P7_REUSE'):
            if identity(artifacts, name) != e.read(previous / 'identity.json'):
                raise ValueError('artifact changed during copy')
        save(artifacts / 'identity.json', identity(artifacts, name))
        binary = artifacts / 'pilot'
        report = stage / 'report'
        report.mkdir()
        if os.getenv("POC7_CSV_ROOT"):
            from csv_cpp import snapshot
            csv_before = snapshot(name)
        result = json.loads(e.run(stage, binary, 'loop-run', 'shipped', '1', report,
                                  PILOT_DATA=str(book), PILOT_REPS='1'))
        verify_identity(artifacts, name)
        if os.getenv("POC7_CSV_ROOT") and (result.get("input_format") != "csv" or snapshot(name) != csv_before):
            raise ValueError("CSV inputs changed or the wrong loader ran")
        save(artifacts / 'status.json', result)
        if not result['ok'] or result['errors']['flags'] or result['precision'] != 'f64':
            raise ValueError(result)
        for src, dst in zip((cfg['checker']['shipped_out'], 'discrete_shipped.bin', 'policy.bin'),
                            ('values', 'discrete', 'ids')):
            shutil.copy(report / src, dest / (dst + '.bin'))
    else:
        raise ValueError(mode)
    # P4 worker supplies aggregate status. Expand only after successful return.
    np.zeros(schema['points'], '<i8').tofile(dest / 'flags.bin')
    model.close()


if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2], Path(sys.argv[3]).resolve())
