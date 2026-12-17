"""Reconcile canonical source spans, including standalone and joint maintenance."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

from cost_sources import FREEZE,git
from cost_handover import IMPORTS,canonical

ENGINE={f'E{i}' for i in range(1,9)}
GROUPS=('P','C','J','PC','PJ','CJ','PCJ')
INLINE='98257f2d1d2d06039ec3e0b1f0cb8ee10deac429'
HANDOVER='a7aebbb3288400c043fc14633478386c4d2f4566'
PREVIOUS='7ac929bd67b9e9183be3f3d5c828bb5ff69d66ad'


def phase(path,role,line):
    if role not in ENGINE:
        return ''
    if role in {'E1','E2','E3'}:
        return 'compiler'
    if role in {'E4','E5'}:
        if path.endswith(('/RecursivePilot.cs','/PilotSchedule.cs','/PilotWindow.cs','/RecursiveEmitter.cs','/RecursiveHot.cs','/ScheduledEmitter.cs','/Compiler.cs','/HandoverSchedule.cs',
                          '/export_schedule.py','/gen.py','/gather_gen.py','/main.jl',
                          '/p_wide.py','/csv_cpp.py','/p_experiment.py','/cpp_patch.py','/stage_native.jl')):
            return 'compiler'
        if ((path.endswith('/NativeCells.jl') and line>=339) or
                (path.endswith('/Cells.jl') and line>=482) or
                (path.endswith('/pilot_space.jl') and line>=34) or
                (path.endswith('/loop.jl') and line>=202 and not (346<=line<372 or 564<=line<587))):
            return 'compiler'
    return 'runtime'


def digest(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def summary(table):
    # This union is on authoritative rows. No digest-based deduplication.
    totals={}
    for group in GROUPS:
        rows=[r for r in table if set(group)&set(r['route'])]
        values=Counter()
        for row in rows:
            role=row['component']
            n=row['sloc']
            values[role]+=n
            values['occupied']+=row['lines']
            values['normalized']+=n
            if role in ENGINE:
                values['E']+=n
                values[row['phase']]+=n
                values['engine_tokens']+=row['tokens']
                values['engine_occupied']+=row['lines']
            elif role in {'A','M'}:
                values[role+'_'+row['product']]+=n
        if values['E']!=values['compiler']+values['runtime'] or values['E']!=sum(values[r] for r in ENGINE):
            raise ValueError('compiler/runtime reconciliation')
        values['E+A+I']=values['E']+values['A']+values['I']
        values['with_model']=values['E+A+I']+values['M']
        if values['with_model']+values['X']!=values['normalized']:
            raise ValueError('source reconciliation')
        totals[group]=values
    return totals


def csv_rows(dest,rows):
    with dest.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def origin_path(study,name):
    return (study.parents[1] if name.startswith('lifelib/') else study)/name


def origins(study,table):
    # Compare complete authoritative files at the entry pin, never staged copies.
    prefix='devnotes/platform-study/'
    imported={canonical(spec):spec[1] for _,spec,_ in IMPORTS.values()}
    files=sorted({r['origin'].split('#Projection.')[0] for r in table
                  if not r['origin'].startswith('kit/') and r['origin'] not in imported})
    old={}
    for line in git(study,'ls-tree','--full-tree',FREEZE['base'],'--',
                    *(f if f.startswith('lifelib/') else prefix+f for f in files)).decode().splitlines():
        details,path=line.split('\t',1)
        old[path.removeprefix(prefix)]=details.split()[2]
    descriptions={}
    for file in files:
        data=origin_path(study,file).read_bytes()
        oid=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        status='new' if file not in old else 'inherited' if old[file]==oid else 'edited'
        descriptions[file]=status
    for row in table:
        origin=row['origin'].split('#Projection.')[0]
        if origin in imported:
            row.update(repository='kit' if origin.startswith('kit/') else 'lifelib',
                       provenance='handover',pin=imported[origin])
        elif origin.startswith('kit/'):
            row.update(repository='kit',provenance='imported',pin=FREEZE['toolkit'])
        else:
            row.update(repository='lifelib',provenance=descriptions[origin],pin=FREEZE['base'])


def report(dest,table,dependencies,rules):
    totals=summary(table)
    reviewed={group:sum(bool(set(group)&set(r["routes"])) for r in rules) for group in GROUPS}
    lines=['<!-- cost-start -->','## Development source measured at canonical origins','',
           '| Measure | Python → C++ | C# | Julia |','|---|---:|---:|---:|']
    for label,key in [('Engine E','E'),('Compiler within E','compiler'),('Runtime and integration within E','runtime'),
                      ('Engine occupied lines','engine_occupied'),('Engine syntax tokens','engine_tokens'),
                      ('Source and binding','E1'),('Types and semantics','E2'),('Planning','E3'),
                      ('Recursion','E4'),('Scheduling and loops','E5'),('Numeric and data','E6'),
                      ('Portfolio','E7'),('Integrity','E8'),('Boilerplate A','A'),('Support I','I'),
                      ('E + A + I','E+A+I'),('Models M','M'),('Including M','with_model'),
                      ('Experiments and unstaged source','X')]:
        lines.append('| '+label+' | '+' | '.join(f'{totals[r][key]:,}' for r in 'PCJ')+' |')
    lines.insert(5,"| Reviewed obligations | "+" | ".join(str(reviewed[r]) for r in "PCJ")+" |")
    for product in ('myga','va','ulsg'):
        lines.append('| '+product.upper()+' M / A | '+' | '.join(
            f"{totals[r]['M_'+product]:,} / {totals[r]['A_'+product]:,}" for r in 'PCJ')+' |')
    lines+=['','Line counts are normalized unless labelled occupied. Tokens and obligations are separate counts. '
            'These figures cover the inventoried sources. They cannot establish production E.','',
            '| Route | Joint E | E + A + I | Including M |','|---|---:|---:|---:|']
    for r in GROUPS[3:]:
        c=totals[r]
        lines.append(f"| {r} | {c['E']:,} | {c['E+A+I']:,} | {c['with_model']:,} |")
    snapshots=[]
    for commit in (INLINE,HANDOVER,PREVIOUS):
        prior=git(Path(__file__).parent,'show',commit+':devnotes/platform-study/platform-choice/poc7/cost_totals.json')
        old=json.loads(prior)['groups']
        lines+=['','### Earlier development snapshot at '+commit[:8],'',
                '| Measure | P | C | J |','|---|---:|---:|---:|']
        for label,key in [('Engine E','E'),('Compiler','compiler'),('Runtime','runtime'),
                          ('E + A + I','E+A+I'),('Including M','with_model')]:
            lines.append('| '+label+' | '+' | '.join(f'{old[r][key]:,}' for r in 'PCJ')+' |')
        lines+=['| Change in measured E | '+' | '.join(f"{totals[r]['E']-old[r]['E']:+,}" for r in 'PCJ')+' |']
        snapshots.append(dict(commit=commit,sha256=hashlib.sha256(prior).hexdigest()))
    lines+=[
            '', 'Changes combine new code and changes in coverage. None counts as a verified saving.',
            '', '### Staged handover source included above','',
            'The replay driver retains the projection routines, policy selector and one policy field '
            'declaration per model. X includes unstaged sections of their pinned files.','',
            '| Staged name | Route | E | A | I | X | Pinned source |','|---|---|---:|---:|---:|---:|---|']
    for staged,(route,spec,_) in IMPORTS.items():
        name=canonical(spec)
        rows=[r for r in table if r['origin']==name]
        if not rows or any(r['pin']!=spec[1] or r['route']!=route for r in rows):
            raise ValueError('missing or stale charged import '+name)
        counts=Counter()
        for row in rows:
            key=row['component']
            counts['E' if key in ENGINE else key]+=row['sloc']
        lines.append(f"| {staged} | {route} | {counts['E']} | {counts['A']} | {counts['I']} | {counts['X']} | {name} @ {spec[1][:8]} |")
    lines+=['','| Unsettled files | P | C | J |','|---|---:|---:|---:|']
    for label,status in [('Fork and cache specifications','ownership pending'),
                         ('Historical release dependencies','historical release only')]:
        ceilings=[]
        for r in 'PCJ':
            subset=[d for d in dependencies if d[0]==r and d[-2]==status]
            absent=any(d[0]==r and d[-2]=='unavailable' for d in dependencies)
            ceilings.append('unavailable' if absent and status=='ownership pending'
                            else '0 to '+format(sum(d[6] for d in subset),',') if subset else '—')
        lines.append('| '+label+' | '+' | '.join(ceilings)+' |')
    lines+=['','Ranges are physical lines of the listed disputed files only. '
            'A dash means no files in that inventory. Neither range bounds the full solution.',
            '<!-- cost-end -->']
    (dest/'cost_summary.md').write_text('\n'.join(lines)+'\n')
    (dest/'cost_totals.json').write_text(json.dumps(dict(
        qualified=False,sources=digest(table),dependencies=digest(dependencies),groups=totals,
        rules=digest(rules),reviewed_obligations=reviewed,
        previous=snapshots[2],handover=snapshots[1],inline=snapshots[0]),
        sort_keys=True,indent=2)+'\n')
    ranking=[]
    for route in 'PCJ':
        counts=Counter()
        for row in table:
            if route in row['route'] and row['component'] in ENGINE:
                counts[row['origin'],row['component']]+=row['sloc']
        for index,((source,role),n) in enumerate(counts.most_common(10),1):
            ranking.append(dict(route=route,rank=index,source=source,role=role,sloc=n))
    csv_rows(dest/'cost_largest.csv',ranking)


def render(summary_file,documentation):
    start='<!-- cost-start -->'
    end='<!-- cost-end -->'
    table=summary_file.read_text().strip()
    doc=documentation.read_text()
    if doc.count(start)!=1 or doc.count(end)!=1 or not table.startswith(start) or not table.endswith(end):
        raise ValueError('invalid cost summary markers')
    documentation.write_text(doc[:doc.index(start)]+table+doc[doc.index(end)+len(end):])


if __name__=='__main__':
    root=Path(__file__).resolve().parent
    render(root/'cost_summary.md',root/'CODE-COST.md')
