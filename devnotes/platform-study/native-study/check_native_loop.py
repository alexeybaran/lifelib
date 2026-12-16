#!/usr/bin/env python3
"""Check compiled projections under new assumptions, books and Cell interfaces."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import study
from distinct_book import make_book


def compare(lang, model, base, original, changed, label, compiled_mode):
    requests = []
    for mode in ('recursive', compiled_mode):
        req = study.request(lang, model, base / label, mode, 'shipped', 1, 1)
        req.update(changed)
        req.update(probeInputs=original['inputs'], probeSupplement=original['supplement'])
        # If the output call interface changed, use that interface in calibration too.
        if label == 'signature':
            req.update(probeInputs=changed['inputs'], probeSupplement=changed['supplement'])
        requests.append(req)
    if lang == 'julia':
        metrics = [study.call(lang, 'compare', dict(requests[1], recursiveOutput=requests[0]['output']))]
    else:
        metrics = [study.call(lang, 'run', req) for req in requests]
    for entry in metrics:
        entry['case'] = label
    outputs = [np.fromfile(req['output'], dtype='<f8') for req in requests]
    if not all(np.isfinite(values).all() for values in outputs):
        raise ValueError(f'{lang} {model} {label} produced non-finite results')
    np.testing.assert_allclose(outputs[1], outputs[0], atol=1e-6, rtol=1e-10)
    return dict(platform=lang, model=model, case=label, values=len(outputs[0]),
                max_abs=float(np.max(np.abs(outputs[1] - outputs[0]))), journal=metrics)


def check(lang, model, points, compiled_mode):
    suffix = '.cs' if lang == 'cs' else '.jl'
    with TemporaryDirectory(prefix='native-edits-') as name:
        root = Path(name)
        original = study.request(lang, model, root, 'recursive', 'shipped', 1, 1)
        fixture = Path(original['inputs'])
        source = Path(original['source']).read_text()
        distinct = root / 'distinct'
        supplement = make_book(model, points, distinct)
        refs = json.loads((distinct / 'refs.json').read_text())
        assumptions = refs['refs']
        # Exercise economic assumptions and move a branch boundary for each
        # product while calibrating against the unchanged shipped assumptions.
        for key in ('expense_maint', 'inflation_rate'):
            value = float.fromhex(assumptions[key]['value'])
            assumptions[key]['value'] = (value * 1.15).hex()
        branch, replacement = {
            'myga': ('lapse_buffer', (0.02).hex()),
            'ulsg': ('mort_improve_max_years', 8),
            'va': ('surr_charge_years', 4),
        }[model]
        assumptions[branch]['value'] = replacement
        (distinct / 'refs.json').write_text(json.dumps(refs))
        yield compare(lang, model, root, original,
                      dict(inputs=str(distinct), supplement=str(supplement)), 'distinct_assumptions', compiled_mode)

        revision = root / ('temporal' + suffix)
        if lang == 'cs':
            change = source.replace(' - Expenses(month) - ', ' - (month == 0 ? Expenses(month) : Expenses(month - 1)) - ')
        else:
            change = source.replace(' - expenses(t) - ', ' - (t == 0 ? expenses(t) : expenses(t - 1)) - ')
        if change == source:
            raise ValueError('The temporal probe did not find the cash-flow expression')
        revision.write_text(change)
        yield compare(lang, model, root, original,
                      dict(inputs=original['inputs'], supplement=original['supplement'], source=str(revision)), 'temporal', compiled_mode)

        changed = root / 'signature'
        changed.mkdir()
        for path in fixture.iterdir():
            if path.name != 'results.json':
                (changed / path.name).symlink_to(path)
        spec = json.loads((fixture / 'results.json').read_text())
        spec.setdefault('calls', {})['expenses'] = ['expenses', 1]
        (changed / 'results.json').write_text(json.dumps(spec))
        revision = root / ('signature' + suffix)
        if lang == 'cs':
            change = source.replace('Expenses(long month)', 'Expenses(long month, long variant)')
            change = change.replace('Expenses(month)', 'Expenses(month, 1)')
        else:
            change = source.replace('function expenses(t)', 'function expenses(t, variant)')
            change = change.replace('expenses(t)', 'expenses(t, 1)')
        if change == source:
            raise ValueError('The signature probe did not find the expense Cell')
        revision.write_text(change)
        yield compare(lang, model, root, original,
                      dict(inputs=str(changed), supplement=original['supplement'], source=str(revision)), 'signature', compiled_mode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform', choices=('cs', 'julia'), action='append')
    parser.add_argument('--model', choices=study.MODELS, action='append')
    parser.add_argument('--mode', choices=('fast', 'static'), default='fast')
    parser.add_argument('--points', type=int, default=128)
    parser.add_argument('--out', type=Path, default=study.ROOT / 'build/loop-regressions')
    args = parser.parse_args()
    if args.points < 1:
        parser.error('--points must be positive')
    directory = args.out.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    for lang in args.platform or ('cs', 'julia'):
        for model in args.model or study.MODELS:
            for result in check(lang, model, args.points, args.mode):
                print(f"{lang} {model} {result['case']}: PASS", flush=True)
                with (directory / 'checks.jsonl').open('a') as log:
                    log.write(json.dumps(result) + '\n')


if __name__ == '__main__':
    main()
