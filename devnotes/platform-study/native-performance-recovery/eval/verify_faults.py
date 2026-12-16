"""Fault-inject copies of a candidate report and its bound build receipt."""

import json
from pathlib import Path
import shutil
import tempfile

import numpy as np

from verify import LANGUAGES, MODES, artifact_files, emit


def reject(name, test):
    try:
        test()
    except (ValueError, FileNotFoundError) as error:
        emit(dict(fault=name, status='rejected', reason=str(error)))
    else:
        raise ValueError(f'validation accepted {name}')


def bind(language, artifacts, row, check):
    check.require(len(row['artifacts']) == 3, 'incomplete build manifest')
    check.require(row['artifacts'] == artifact_files(language, artifacts), 'stale build manifest')
    check.require(row['exit'] == 0 and row['status'] == 'pass', 'unsuccessful candidate run')


def alter(name, path, points):
    data = np.fromfile(path, '<f8' if path.stem == 'values' else '<i8')
    if name == 'nonfinite':
        data[0] = np.inf
    elif name == 'tiny nonzero':
        data[np.flatnonzero(data == 0)[0]] = 1e-20
    elif name in ('reordered rows', 'swapped IDs', 'duplicate row'):
        by_row = data.reshape(points, -1)
        if name == 'duplicate row':
            by_row[1] = by_row[0]
        else:
            by_row[[0, 1]] = by_row[[1, 0]]
    elif name == 'truncated values':
        data = data[:-1]
    elif name in ('FP32 bytes', 'widened FP32'):
        data = data.astype('<f4')
        if name == 'widened FP32':
            data = data.astype('<f8')
    else:
        data[0] += 1
    data.tofile(path)


def injections(language, mode, key, out, check, p4):
    latest = out / 'latest' / language / mode / (key + '.json')
    row = json.loads(latest.read_text())
    attempt = out / row['attempt']
    gold = out / 'gold'
    p4.require(row['hashes'] == check.validate(attempt / 'report', key, gold=gold)['hashes'],
               'original data and candidate receipt differ')
    with tempfile.TemporaryDirectory(dir=out) as path:
        tmp = Path(path)
        artifacts = tmp / 'artifacts'
        shutil.copytree(attempt / 'artifacts', artifacts)
        bind(language, artifacts, row, check)
        for name in row['artifacts']:
            target = artifacts / name
            data = target.read_bytes()
            target.write_bytes(data + b' ')
            reject('stale ' + name, lambda: bind(language, artifacts, row, check))
            target.write_bytes(data)
        reject('incomplete manifest', lambda: bind(language, artifacts, dict(row, artifacts={}), check))
        bind(language, artifacts, row, check)
        scratch = tmp / 'report'
        shutil.copytree(attempt / 'report', scratch)
        test = lambda: check.validate(scratch, key, gold=gold)
        for name, field in [('nonfinite', 'values'), ('tiny nonzero', 'values'),
                            ('reordered rows', 'values'), ('duplicate row', 'values'),
                            ('swapped IDs', 'ids'), ('truncated values', 'values'),
                            ('FP32 bytes', 'values'), ('widened FP32', 'values'),
                            ('changed decision', 'discrete'), ('nonzero status flag', 'flags')]:
            file = scratch / (field + '.bin')
            alter(name, file, row['ids'])
            reject(name, test)
            shutil.copyfile(attempt / 'report' / file.name, file)
        data = scratch / 'values.bin'
        data.unlink()
        reject('missing values file', test)
        shutil.copyfile(attempt / 'report' / data.name, data)
        require_key = lambda manifest: check.exact_set([key], manifest)
        reject('missing run', lambda: require_key([]))
        reject('duplicate run', lambda: require_key([key, key]))
        test()
        emit(dict(language=language, mode=mode, key=key, status='restored'))


def run(args, out, check, p4):
    failures = 0
    for language in args.language or LANGUAGES:
        for mode in args.mode or MODES:
            for key in args.case or ['amount2-2']:
                try:
                    injections(language, mode, key, out, check, p4)
                except (FileNotFoundError, KeyError, ValueError) as error:
                    emit(dict(language=language, mode=mode, key=key, status='failed', reason=str(error)))
                    failures += 1
    return int(bool(failures))
