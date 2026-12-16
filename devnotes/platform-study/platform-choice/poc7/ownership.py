"""Reconcile reviewed physical spans against a separately supplied source inventory."""
from collections import Counter
import json
from pathlib import Path

POLICY=json.loads(Path(__file__).with_name('counting-policy.json').read_text())
ENGINE={f'E{i}' for i in range(1,9)}


def reconcile(files, spans, routes):
    """files maps each authoritative source ID to its executable line numbers.

    Staged copies resolve to the original ID before this step. Maintained clones
    must have distinct IDs even if the bytes match. No inference from path names.
    """
    seen=set()
    totals={route:Counter() for route in routes}
    obligations={}
    for span in spans:
        source=span['source']
        role=span['role']
        consumers=set(span['routes'])
        if role not in POLICY['categories'] or not span['owner'] or not consumers or consumers-set(routes):
            raise ValueError('unresolved ownership')
        first,last=span['first'],span['last']
        if source not in files or first<1 or last<first:
            raise ValueError('invalid span')
        lines={(source,i) for i in files[source] if first<=i<=last}
        if not lines or seen & lines:
            raise ValueError('empty or overlapping classifications')
        seen.update(lines)
        for route in consumers:
            totals[route][role]+=len(lines)
            if role in ENGINE:
                if not span.get('rules'):
                    raise ValueError('missing engine obligation')
                totals[route]['E']+=len(lines)
                for rule in span['rules']:
                    obligations.setdefault((route,rule),set()).add(source)
    if seen!={(s,i) for s,indices in files.items() for i in indices}:
        raise ValueError('missing source or unassigned lines')
    for route,counts in totals.items():
        if not counts['E']:
            raise ValueError(f'{route}: no verified engine owner')
        counts['E+A+I']=counts['E']+counts['A']+counts['I']
        counts['rules']=sum(r==route for r,_ in obligations)
    return totals


def credit(before,after,removed):
    """A saving requires a reviewed removal of maintained engine responsibility."""
    if before['E']-after['E']!=removed:
        raise ValueError('unreconciled engine saving')
    return removed
