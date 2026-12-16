"""Offline evaluator. Numerical receipts do not certify compiler provenance."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np
from books import OUT, GOLD, HERE
from reference import CASES, errors, require, e

ROUTES = ('py', 'cs', 'jl')
BOUNDARIES = ('recursive', 'cpu')
FILES = ('ids', 'flags', 'discrete', 'values')


def exact_set(wanted, actual):
    require(Counter(wanted) == Counter(actual), 'missing, extra or duplicate result',
            Counter(wanted) - Counter(actual), Counter(actual) - Counter(wanted))


def hashed(a):
    return hashlib.sha256(a.tobytes()).hexdigest()


def validate(folder, key, gold=GOLD, original=False):
    tick = time.perf_counter()
    metadata = gold/(key+'.json')
    audit = e.read(metadata)
    require(audit['key'] == key, 'reference key')
    exact_set([n+'.bin' for n in FILES], [p.name for p in folder.iterdir()])
    receipt = dict(oracle=e.digest(metadata),input=audit['inputs'],hashes={})
    with np.load(gold/(key+'.npz'), allow_pickle=False) as ref:
        for field in FILES:
            path = folder / (field+'.bin')
            expected = ref[field]
            require(hashed(expected)==audit['digests'][field], 'corrupt reference', field)
            if field == 'values' and original and key == 'base-2':
                expected = expected[:,:20]
            require(path.stat().st_size==expected.nbytes, 'byte length', field)
            arr = np.fromfile(path,expected.dtype).reshape(expected.shape)
            receipt['hashes'][field] = hashed(arr)
            if field == 'values':
                mismatch = errors(expected,arr)
                if expected.shape[1] == 22:
                    receipt['consumers'] = int(mismatch[:,20:].size)
                    receipt['consumer_errors'] = int(mismatch[:,20:].sum())
                receipt['max_abs'] = float(abs(expected-arr).max())
            else:
                mismatch = expected != arr
            receipt[field] = arr.size
            if mismatch.any():
                ix = tuple(map(int,np.argwhere(mismatch)[0]))
                label = ''
                if arr.ndim == 3:
                    label = audit['labels' if field=='discrete' else 'columns'][ix[1]]
                raise ValueError((field,label, int(mismatch.sum()), ix,
                                  expected[ix].item(),arr[ix].item()))
    receipt.update(checked_s=time.perf_counter()-tick, status='pass')
    return receipt


def source_snapshot(route):
    root = HERE.parent/route
    if not root.is_dir():
        return {}
    return {f.name:e.digest(f) for f in sorted(root.iterdir())
            if f.suffix in ('.py','.cs','.jl','.csproj','.sh')}


def collect(cases=CASES, routes=ROUTES, out=OUT):
    failed = missing = 0
    for route in routes:
        sources = source_snapshot(route)
        for mode in BOUNDARIES:
            for key in cases:
                folder = out/route/mode/key
                row = dict(route=route,mode=mode,key=key, reviewer_snapshot=sources)
                if not folder.is_dir():
                    row['status'] = 'missing'
                    missing += 1
                else:
                    try:
                        if route == 'cs':
                            name = key.rsplit('-',1)[0] if key[-1].isdigit() else key
                            artifacts = out/route/'artifacts'/mode/name
                            row['artifact'] = e.digest(artifacts/'Policy.dll')
                            row['effective_source'] = e.digest(artifacts/'Source.cs')
                            row['plan'] = e.digest(artifacts/'plan.json')
                        row.update(validate(folder,key))
                    except Exception as exc:
                        row.update(status='failed', reason=str(exc))
                        failed += 1
                print(json.dumps(row,sort_keys=True), flush=True)
    print(f'failed={failed} missing={missing}', file=sys.stderr)
    return 1 if failed else 2 if missing else 0


if __name__ == '__main__':
    sys.exit(collect(sys.argv[1:] or CASES))
