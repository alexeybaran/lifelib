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


def reviewed_sources(dest):
    """Small manually inspected compiler components, excluding all unreviewed sources."""
    import ast
    import csv
    import hashlib
    from pathlib import Path
    study=Path(__file__).resolve().parents[2]
    selected=[
        ('P','platform-choice/p/normalize.py','E3','P-scan','annual time analysis and partial helper normalization'),
        ('C','native-performance-recovery/cs/RecursiveEmitter.cs','E4','C-cache','typed lazy cache generator including templates'),
        ('J','native-performance-recovery/jl/clock.jl','E3','J-range','symbolic integer clock analysis'),
    ]
    files={}
    spans=[]
    rows=[]
    for route,path,role,rule,detail in selected:
        data=(study/path).read_bytes()
        source=data.decode()
        marker='//' if route=='C' else '#'
        if (route=='C' and '/*' in source) or (route=='J' and ('#=' in source or '"""' in source)):
            raise ValueError(f'{path} requires a new documentation review')
        skip=set()
        if route=='P':
            for n in ast.walk(ast.parse(source)):
                if isinstance(n,(ast.Module,ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)) and ast.get_docstring(n) is not None:
                    skip.update(range(n.body[0].lineno,n.body[0].end_lineno+1))
        lines=source.splitlines()
        files[path]={i for i,line in enumerate(lines,1) if i not in skip and line.strip()
                     and not line.lstrip().startswith(marker)}
        spans.append(dict(source=path,first=1,last=len(lines),role=role,owner='study',routes=route,rules=[rule]))
        rows.append([route,path,hashlib.sha256(data).hexdigest(),1,len(lines),len(files[path]),role,rule,detail])
    reconcile(files,spans,'PCJ')
    with (dest/'ownership.csv').open('w',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(['route','origin','sha256','first','last','source_lines','component','rule','reviewed_scope'])
        writer.writerows(rows)
