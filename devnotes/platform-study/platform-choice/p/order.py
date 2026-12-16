"""Audit each MYGA direct current-month edge in plan and generated C++."""
import hashlib
import json
from pathlib import Path
import re
import sys


def walk(obj):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from walk(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from walk(value)


def audit(work, case):
    cpu = work / 'cpu/artifacts'
    query = json.loads((work / 'recursive/artifacts/query.json').read_text())
    source = (cpu / 'effective.json').read_bytes()
    if not query['untouched'] or source != (work / 'recursive/artifacts/effective.json').read_bytes():
        raise ValueError('no lazy witness or different effective sources')
    plan = json.loads((cpu / 'myga.json').read_text())
    header = (cpu / 'model.h').read_text()
    order = [c['name'] for c in plan['month']['cells']]
    details = {}
    for cell in plan['month']['cells']:
        name = cell['name']
        if name not in ('commissions', 'expenses'):
            continue
        reads = sorted({n['name'] for n in walk(cell['stmts']) if n.get('op') == 'cur'})
        body = re.search(rf'^PILOT_DEV double cb_{name}\([^;\n]+\{{\n(.*?)^\}}', header, re.M | re.S)[1]
        sites = [i for i, line in enumerate(header.splitlines(), 1)
                 if f's->c_{name} = cb_{name}(' in line]
        details[name] = dict(position=order.index(name)+1, reads=reads, lines=sites,
                             expression=body.strip(), source=cell['formula'])
    if case.startswith('M-'):
        producer, consumer = ('expenses', 'commissions') if case == 'M-forward' else ('commissions', 'expenses')
        a, b = details[producer], details[consumer]
        if (a['position'] >= b['position'] or producer not in b['reads']
                or f's->c_{producer}' not in b['expression'] or not a['lines']
                or not all(i < j for i, j in zip(a['lines'], b['lines'], strict=True))):
            raise ValueError((case, details))
    return dict(case=case, source=hashlib.sha256(source).hexdigest(),
                untouched=query['untouched'], diff=(cpu / 'edit.diff').read_text(), graph=details)


for label in ('myga-base', 'myga-transfer', 'M-forward', 'M-reverse', 'U1'):
    print(json.dumps(audit(Path(sys.argv[1]) / 'screen/P' / label, label)))
