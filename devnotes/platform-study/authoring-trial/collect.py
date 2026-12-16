"""Reopen all files and verify before committing any set as passed."""
from worker import *
from mutations import runset

ROUTES=['py','cs','jl']

def collect(work,cases,dest):
    archive={}
    expected=[(route,f'{case}-{w}') for route in ROUTES for case in cases for w in widths(case)]
    seen=[]
    for route in ROUTES:
        for case in cases:
            entry=e.read(work/f'{route}-{case}.json')
            seal=entry.pop('bundle')
            check(sha(entry)==seal,'changed receipt')
            entry['bundle']=seal
            root=Path(entry['stage'])
            exe=root/'cpp/build/va/f64/bin/pilot'
            check(all(entry[k]==v for k,v in identity(root,exe).items()),'stale revision')
            check(entry['route']==route and entry['case']==case,'wrong case')
            check(entry['author']==e.digest(work/(route+'2')/(case+'.json')),'stale author')
            for item in entry['runs']:
                status(item['worker'])
                key=item['key']
                w=key.split('-')[-1]
                seen.append((route,key))
                out=root/('out'+w)
                check(inputs(Path(item['worker']['data']))==item['input'],'input changed')
                files=[out/x for x in ('va_results.bin','discrete_shipped.bin','policy.bin')]
                stats=verify(work,key,files,entry['columns'])
                check(all(item[k]==v for k,v in stats.items()),'stale output')
                path=work/(route+w)
                files=[path/(case+x) for x in ('.bin','.i64','.ids')]
                native=verify(work,key,files,entry['columns'][:20],True)
                native['author']=e.digest(path/(case+'.json'))
                check(native==e.read(work/f'native-{route}-{key}.json'),'stale native')
                archive['native-'+route+'-'+key]=dict(stats=native,producer=e.read(path/(case+'.json')))
                archive['oracle-'+key]=e.read(work/(key+'.json'))
            archive[route+'-'+case]=entry
    runset(expected,seen)
    dest.mkdir(exist_ok=True,parents=True)
    for k,obj in archive.items(): save(dest/(k+'.json'),obj)
    save(dest/'accepted.json',dict(runs=seen,status='pass',files={k:e.digest(dest/(k+'.json')) for k in archive}))
    print(len(seen),'native plus integrated pairs verified')

if __name__=='__main__': collect(Path(sys.argv[1]),sys.argv[3:] or CASES,Path(sys.argv[2]))
