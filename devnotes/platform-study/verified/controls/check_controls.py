"""Additional numeric checks for the historical bench_loops controls. Run in native-study."""
from hashlib import sha256
import json
from pathlib import Path
import statistics
import sys
import numpy as np


def audit(group, language):
    book = '256' if group in ('control','native256') else ("timing" if group == "timing" else "shipped")
    modes = {'control': [('pilot',language), ('pilot',{'cs':'cs-roslyn','julia':'julia-memory'}[language])],
             'original': [('pilot-recursive',language)]}.get(group, [('native-recursive',language), ('fast',language)])
    names = {'myga':'myga', 'ulsg':'unseen', 'va':'va'}
    expected = {(m, mode, backend) for m in names for mode, backend in modes}
    directory = Path('build') / (group + ('-jl' if language == 'julia' else ''))
    for line in (directory / 'runs.jsonl').read_text().splitlines():
        row = json.loads(line)
        model, mode, backend = row['model'], row['comparison_mode'], row['comparison_backend']
        if row.get('book', row.get('request', {}).get('book')) != book or row['comparison_workers'] != 1:
            raise ValueError('book or worker count changed')
        expected.remove((model, mode, backend))
        task = names[model]
        data = Path('../round2') / (task + '-inputs')
        spec = json.loads((data / 'results.json').read_text())
        ref = np.fromfile(data/'results_shipped.bin', '<f8').reshape(spec['points'],len(spec['quantities']),spec['T'])
        if book == "timing":
            ref = np.fromfile(data/"expected_timing.bin", "<f8").reshape(ref.shape[1:])
        if book == '256':
            ref = ref[np.arange(256) % len(ref)].sum(axis=0)
        metric = row['metrics'][-1]
        if mode == 'pilot':
            if not metric['ok'] or metric['precision'] != 'f64' or metric['errors']['flags']:
                raise ValueError(metric)
            file = Path(metric['out'])
        elif mode == 'pilot-recursive':
            file = directory / mode / language / model / book / '1' / (task + '_results.bin')
        else:
            file = Path(row['request']['output'])
        if file.stat().st_size != ref.nbytes:
            raise ValueError(file)
        actual = np.fromfile(file, '<f8').reshape(ref.shape)
        errors = abs(actual - ref)
        bad = (~np.isfinite(ref) | ~np.isfinite(actual) | (errors > 1e-6 + 1e-10*abs(ref))
               | ((ref == 0) & (actual != 0)))
        print(json.dumps(dict(model=model, mode=mode, backend=backend, book=book,
                              sha256=sha256(file.read_bytes()).hexdigest(), shape=ref.shape,
                              max_error=float(errors.max()), failures=int(bad.sum()),
                              warm_s=statistics.median(metric.get('WarmSeconds') or metric.get('runs_s') or [metric.get('warm_run_s')]))))
        if bad.any():
            raise ValueError((file, np.argwhere(bad)[0]))
    if expected:
        raise ValueError(expected)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('language', choices=['cs', 'julia'])
    parser.add_argument('groups', nargs='+', choices=['control', 'native', 'native256', 'original', 'timing'])
    args = parser.parse_args()
    for group in args.groups:
        audit(group, args.language)
