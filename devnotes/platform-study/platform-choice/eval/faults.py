"""Independent checker probes and real stale-image replay on the P5 C# driver."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np

STUDY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(STUDY / 'end-to-end-trial/eval'))
from check import validate, e, require


def emit(case, **detail):
    print(json.dumps(dict(test=case, **detail), sort_keys=True), flush=True)


def corrupt(report, gold):
    validate(report, 'M-forward', gold)
    for fault, name in [('swapped', 'ids'), ('decision', 'discrete'), ('flag', 'flags'),
                        ('shape', 'values'), ('missing', 'values'), ('nan', 'values'),
                        ('tiny-at-zero', 'values')]:
        path = report / (name + '.bin')
        saved = path.read_bytes()
        a = np.frombuffer(saved, '<f8' if name == 'values' else '<i8').copy()
        if fault == 'swapped':
            a[:2] = a[:2][::-1]
        elif fault == 'shape':
            a = a.reshape(14, 16, 495).transpose(0, 2, 1)
        elif fault == 'missing':
            a = a[:-16*495]
        elif fault == 'nan':
            a[0] = np.nan
        elif fault == 'tiny-at-zero':
            a[np.flatnonzero(a == 0)[0]] = 1e-30
        else:
            a[0] += 1
        a.tofile(path)
        try:
            validate(report, 'M-forward', gold)
        except ValueError as exc:
            emit(fault, status='blocked', error=str(exc))
        else:
            raise RuntimeError(f'accepted {fault}')
        finally:
            path.write_bytes(saved)


def review(home, driver, work):
    data = work / 'data'
    shutil.copytree(driver, data)
    gold = home / 'gold'
    dst = work / 'run'
    art = dst / 'artifacts/cpu'
    env = dict(os.environ, CS_MODE='cpu', CS_REPORT='full', CS_REUSE='0')
    env.pop('CS_BOOK', None)
    env.pop('CS_CACHE', None)

    def launch(case, key, *, reuse=False, alternate=False, failure=None):
        folder = dst / 'cpu' / (case if case.startswith('myga') else case + '-2')
        if folder.exists():
            shutil.rmtree(folder)
        settings = dict(env, CS_REUSE=str(int(reuse)))
        if alternate:
            source = home / 'books/threshold-alternate'
            shutil.copytree(source, data / 'books/override', ignore=shutil.ignore_patterns('formulas.json'))
            settings['CS_BOOK'] = str(source)
        result = subprocess.run(['dotnet', data / 'bin/Trial.dll', data, dst, case],
                                capture_output=True, text=True, env=settings)
        row = json.loads(result.stdout.splitlines()[-1])
        if failure:
            require(result.returncode and not folder.exists() and failure in row['error'], row)
            emit(key, status='blocked', error=row['error'].splitlines()[0].replace(str(work), '$WORK'))
            return
        require(not result.returncode, row)
        receipt = validate(folder, key, gold)
        receipt.pop('checked_s')
        for field, file in [('source', 'Source.cs'), ('image', 'Policy.dll'), ('plan', 'plan.json')]:
            receipt[field] = e.digest(art / case / file)
            require(receipt[field] == row[field].lower(), field)
        emit(key, reuse=reuse, **receipt)
        return receipt['image']

    launch('myga-base', 'myga-base')
    source = (data / 'myga.cs').read_text()
    old = 'Assumptions.CommRateAcq * Premiums(month)'
    require(source.count(old) == 1, 'source drift')
    edit = data / 'edit-myga-forward.cs'
    edit.write_text(source.replace(old, old + ' + 0.01 * Expenses(month)'))
    launch('myga-forward', 'M-forward')
    corrupt(dst / 'cpu/myga-forward', gold)
    edit.write_text(source)
    launch('myga-forward', 'old-source', reuse=True, failure='stale or mismatched source')
    edit.write_text((art / 'myga-forward/Source.cs').read_text())
    shutil.copyfile(art / 'myga-base/Policy.dll', art / 'myga-forward/Policy.dll')
    launch('myga-forward', 'old-image', reuse=True, failure='stale or mismatched image')
    image = launch('regression-threshold', 'regression-threshold-2')
    changed = launch('regression-threshold', 'regression-threshold-2-alternate',
                     reuse=True, alternate=True)
    require(image == changed, 'binary drift')


if __name__ == '__main__':
    base = Path(sys.argv[1]).resolve()
    origin = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else base / 'native/cs/driver'
    with tempfile.TemporaryDirectory() as tmp:
        review(base, origin, Path(tmp))
