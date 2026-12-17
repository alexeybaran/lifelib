"""Inspect a verified mx2cy F worker, without writing to the build or changing its code."""
import argparse
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CASES = {'ulsg-base': ('ULSG', 80), 'S-fee': ('ULSG', 80),
         'myga-base': ('MYGA', 0), 'myga-transfer': ('MYGA', 0),
         'base-2': ('VA', 2), 'amount2-2': ('VA', 2)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def receipt(name, **filters):
    data = (HERE/'evidence'/(name+'.jsonl')).read_text().splitlines()
    result, = (r for r in map(json.loads, data) if all(r[k] == v for k,v in filters.items()))
    return result


def cache_layout(projection, generated):
    """Parse only the native Projection struct. Never dereference a field or follow pointers."""
    cls = type(projection)
    require(sys.implementation.name == 'cpython' and ctypes.sizeof(ctypes.c_void_p) == 8
            and cls.__name__ == '_c_Projection', 'unsupported object ABI')
    c = generated.read_text()
    require('Py_ssize_t shape[8];' in c and 'Py_ssize_t suboffsets[8];' in c
            and 'int ready;\n  double base;\n  double exponent;\n  double value;' in c,
            'unsupported auxiliary struct layout')
    body, = re.findall(r'^struct __pyx_obj_\w+_c_Projection \{\n([^}]+)\};', c, re.M)
    fields, slots = [], {}
    for line in body.splitlines():
        typename, name = line.strip().rstrip(';').rsplit(' ', 1)
        if name == '__pyx_base':
            kind = ctypes.c_char * cls.__base__.__basicsize__
        elif name.startswith('*'):
            name, kind = name[1:], ctypes.c_void_p
        elif typename.endswith('_PowerMemo'):
            kind = ctypes.c_double * 4
        else:
            kind = {'int': ctypes.c_int, 'short': ctypes.c_short, 'PY_LONG_LONG': ctypes.c_longlong,
                    'double': ctypes.c_double, '__Pyx_memviewslice': ctypes.c_ssize_t * 26}[typename]
        dims = tuple(map(int, re.findall(r'\[(\d+)\]', name)))
        name = name.split('[')[0]
        if name.startswith('_has_'):
            require(kind in (ctypes.c_int, ctypes.c_short), 'unknown cache tag')
            slots[name[5:]] = (kind, dims)
        fields.append((name, kind * math.prod(dims) if dims else kind))
    class Projection(ctypes.Structure):
        _fields_ = fields
    require(ctypes.sizeof(Projection) == cls.__basicsize__, 'native size mismatch')
    return {name: (getattr(Projection, '_has_'+name).offset, kind, dims)
            for name,(kind,dims) in slots.items()}


def snapshot(projection, layout):
    import numpy as np
    # Copy only the tag arrays. Hold projection alive until the last read.
    result = {}
    for name, (offset, kind, dims) in layout.items():
        size = ctypes.sizeof(kind) * math.prod(dims)
        require(0 <= offset <= type(projection).__basicsize__ - size, 'invalid offset')
        data = ctypes.string_at(id(projection)+offset, size)
        tags = np.frombuffer(data, dtype=kind).reshape(dims)
        require(tags.min() >= 0 and tags.max() <= 1, 'unexpected cache tag '+name)
        result[name] = tags
    return result


def total(tags):
    return sum(int(a.sum()) for a in tags.values())


def probe(root, case):
    import numpy as np
    product, active = CASES[case]
    key = 'unseen' if product == 'ULSG' else product.lower()
    name = product+'_US_SEC'
    work = root/'mx2cy'/case/'F'
    build = work/'build'/key
    proof = receipt('portfolio', route='P', side='F', mode='recursive', case=case)['report']
    identity = work/'identity.json'
    require(digest(identity) == proof['artifact'], 'unverified worker manifest')
    hashes = json.loads(identity.read_text())
    def verify():
        require(digest(identity) == proof['artifact'] and
                all(digest(work/path) == sha for path,sha in hashes.items()), 'stale build')
        for mode in ('recursive', 'cpu'):
            row = receipt('runs', route='P', case=case, mode=mode)
            require(row['artifacts']['effective.json'] == hashes['effective.json'], 'revision mismatch')
    verify()
    meta = receipt('references', case=case)
    with np.load(root/'gold'/(case+'.npz')) as file:
        values = file['values']
    require(hashlib.sha256(values.tobytes()).hexdigest() == meta['digests']['values'], 'stale gold')
    sys.path.insert(0, str(work/'pilot/incumbent/src'))
    import sec_run
    model = sec_run.load(build, name)
    p = model.Projection[0]
    module = Path(sys.modules[type(p).__module__].__file__).resolve()
    require(module.suffix == '.so' and str(module.relative_to(work)) in hashes, 'unexpected projection')
    generated = module.with_name('_mx_classes.c')
    layout = cache_layout(p, generated)
    current = snapshot(p, layout)
    require(total(current) == 0, 'precomputed projection')
    calls = []
    for cell, args in [('pols_if_at', (120, 1)), ('pols_if_at', (3, 1)),
                       ('pols_if_at', (120, 1)), ('expenses', (active,)), ('expenses', (active,))]:
        hit = bool(current[cell][args])
        value = getattr(p, cell)(*args)
        column = 'pols_if' if cell == 'pols_if_at' else cell
        expected = float(values[0, meta['columns'].index(column), args[0]])
        require(math.isfinite(value) and (value == 0 if expected == 0 else
                abs(value-expected) <= 1e-6+1e-10*abs(expected)), 'wrong answer '+cell)
        after = snapshot(p, layout)
        require(after[cell][args] == 1 and not after['net_cf'].any(), 'missing or eager cache fill')
        require(all((after[k] >= v).all() for k,v in current.items()), 'cache reset')
        delta = total(after) - total(current)
        require((delta == 0) == hit, 'unexpected cache change')
        calls.append(dict(cell=cell, args=args, value=value, expected=expected, hit=hit, new_slots=delta))
        current = after
    require(not calls[0]['hit'] and calls[2]['hit'] and not calls[3]['hit'] and calls[4]['hit'],
            'missing observed miss or repeat hit')
    untouched = sorted(k for k,v in current.items() if not v.any())
    del p, model.Projection[0]
    fresh = model.Projection[0]
    require(total(snapshot(fresh, layout)) == 0, 'cache survived deletion')
    verify()
    return dict(case=case, mode='recursive', route='P', side='F', policy_index=0,
                artifact=proof['artifact'], source=hashes['effective.json'], module=digest(module),
                generated_c=digest(generated), gold=meta['digests']['values'],
                available_slots=sum(v.size for v in current.values()), populated=total(current),
                untouched=untouched, calls=calls, initial_slots=0, recreated_slots=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=os.environ.get('RUN'))
    parser.add_argument('--case', choices=CASES)
    args = parser.parse_args()
    if not args.root:
        parser.error('set RUN or supply --root')
    root = args.root.resolve()
    if args.case:
        print(json.dumps(probe(root, args.case), sort_keys=True))
        return
    results = {}
    for case in CASES:
        command = [root/'inc/venv/bin/python', '-IB', __file__, '--root', root, '--case', case]
        row = json.loads(subprocess.check_output(command, timeout=90))
        require(row['case'] == case, 'case drift')
        results[case] = row
    for base, edit in zip(list(CASES)[::2], list(CASES)[1::2]):
        a, b = results[base], results[edit]
        require(all(a[key] != b[key] for key in ('artifact', 'source', 'module')) and
                a['calls'][-1]['value'] != b['calls'][-1]['value'], 'inactive edit')
    for row in results.values():
        print(json.dumps(row, sort_keys=True))


if __name__ == '__main__':
    main()
