"""Public modelx and C++ runner. Data Cells read the original product CSVs."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
PRODUCTS = HERE.parents[3] / 'lifelib/libraries/uslib/products'


def read_projection(book, case):
    import csv_inputs
    from bookcheck import positions
    product = ('myga' if case.startswith(('myga-', 'M-')) or case == 'U1'
               else 'ulsg' if case.startswith(('ulsg-', 'S-')) else 'va')
    values = csv_inputs.load(product)
    schema = json.loads((book / 'data.json').read_text())
    if product == 'va':
        positions(book, values)
    refs = json.loads((book / 'refs.json').read_text())['refs']
    types = {'float': float.fromhex, 'int': int, 'bool': bool, 'inttuple': tuple}
    return SimpleNamespace(data=csv_inputs.namespace(values, schema),
                           refs={k: types[v['kind']](v['value']) for k,v in refs.items()})


def main(action, *args):
    os.environ['POC7_CSV_ROOT'] = str(Path(os.environ.get('POC7_CSV_ROOT', PRODUCTS)).resolve(strict=True))
    sys.path.insert(0, str(HERE.parent / 'p'))
    if action == 'resident' and not args:
        import runpy
        runpy.run_path(str(HERE.parent / 'p/resident.py'), run_name='__main__')
        return
    if action not in ('verify','verify-bench') or len(args) != 3:
        raise SystemExit('Expected verify or verify-bench CASE MODE OUTPUT, or resident')
    case, mode, target = args
    if case not in ('myga-base','myga-transfer','base-2','amount2-2','ulsg-base','S-fee'):
        raise ValueError('Expected one of the six benchmark revisions')
    if mode not in ('recursive', 'cpu'):
        raise ValueError(mode)
    import run
    import numpy as np
    out = Path(target).resolve()
    out.mkdir(exist_ok=True, parents=True)
    root = Path(os.environ['RUN']).resolve()
    root.mkdir(exist_ok=True, parents=True)
    work = Path(tempfile.mkdtemp(prefix='projection.', dir=root))
    report = work / 'report'
    run.run(case, mode, report)
    import shutil
    for field in ('values','ids','flags','discrete'):
        src = report / (field + '.bin')
        dst = out / src.name
        if action == 'verify-bench' and case == 'base-2' and field == 'values':
            np.fromfile(src,'<f8').reshape(-1,22,735)[:,:20,:].tofile(dst)
        elif action == 'verify-bench' and field == 'discrete':
            dst.write_bytes(b'')
        else:
            shutil.copyfile(src, dst)
    print(json.dumps(dict(route='P',case=case,mode=mode,report=str(out),artifacts=str(work/'artifacts'))))


if __name__ == '__main__':
    main(*sys.argv[1:])
