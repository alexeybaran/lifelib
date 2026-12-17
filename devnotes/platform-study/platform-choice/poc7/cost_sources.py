"""Resolve maintained dependencies at their canonical origins without using staged copies."""
import ast
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
from cost_handover import IMPORTS

HERE=Path(__file__).resolve().parent
FREEZE=json.loads((HERE/'freeze.json').read_text())
PINS=next(ast.literal_eval(s.value) for s in ast.parse((HERE/'incumbent.py').read_text()).body
          if isinstance(s,ast.Assign) and getattr(s.targets[0],'id',None)=='PINS')


def git(repo,*args):
    return subprocess.check_output(['git','-C',str(repo),*args])


def toolkit_sources():
    # The *same* files build P's candidate, as well as an independent control.
    # A control-only exclusion for these units would omit the whole compiled path.
    root=Path(os.environ['KIT'])
    units={
        'sec_models.py':[(1,'I'),(41,'E8'),(59,'X'),(69,'E7'),(75,'I')],
        'sec_build.py':[(1,'I'),(20,'E8'),(30,'X'),(44,'E3'),(68,'E2'),(81,'E1'),
                        (109,'I'),(115,'E2'),(124,'E8'),(135,'X')],
        'gather_gen.py':[(1,'E4'),(41,'E8')],
        'sec_run.py':[(1,'I'),(23,'X'),(41,'E6'),(73,'I'),(80,'E7')],
        'myga.py':[(1,'I'),(31,'E4'),(73,'X'),(83,'E7'),(110,'I'),(116,'X')],
    }
    for name,ranges in units.items():
        path='pilot/incumbent/src/'+name
        data=git(root,'show',FREEZE['toolkit']+':'+path)
        yield 'P','kit/'+path,data.decode(),ranges,''


def csv_sources(study):
    """Charge the original conversion code once, independently of staged copies."""
    p='platform-choice/poc7/'
    def unit(route,file,*ranges):
        return route,file,(study/file).read_text(),ranges,''
    yield unit('CJ',p+'compare_sources.sh',(1,'X'))
    yield unit('PCJ',p+'csv_audit.py',(1,'X'))
    yield unit("PCJ",p+"csv_compare.py",(1,"X"))
    yield unit("PCJ",p+"csv_trace.sh",(1,"X"))
    yield unit('P',p+'csv_inputs.py',(1,'E6'))
    yield unit('P',p+'csv_worker.py',(1,'I'),('def read_projection(','E6'),
               ('def main(','I'),('run.run(case,','E7'),('import shutil','I'))
    yield unit('P',p+'csv_mx2cy.py',(1,'I'),('def identity(','E8'),('def main(','I'),
               ('source = (Path(','E6'),('sec_models.run(','E7'),('if __name__','I'))
    yield unit('P',p+'csv_cpp.py',(1,'I'),('def _digest(','E8'),('def _table(','E6'),
               ('def stage(','E8'),('reader = (DATA / product)','E6'),
               ('sources = {','E8'),("pilot = _once(pilot, '#include",'E6'),
               ('anchor = "    L += table(','E5'),('folder.mkdir(','I'),
               ('return dict(inputs=','E8'))
    yield unit('P',p+'csv_cpp.h',(1,'E6'))
    cpp='gpu-pilot/backends/cpp/data/'
    # The stage drops this writer. Attribute no CSV runtime work to that block.
    yield unit('P',cpp+'table.h',(1,'E6'),('// ---- the prepared-inputs writer','X'),
               ('// step-fill:','E6'))
    from csv_inputs import FOLDERS
    for name,folder in FOLDERS.items():
        yield unit('P',cpp+name+'.cpp',(1,'E6'))
        # These modelx Data cells perform conversion and validation. Their
        # source is outside devnotes. A matching toolkit copy adds no charge.
        path=f'lifelib/libraries/uslib/products/{folder}/{name.upper()}_US_SEC/Data/__init__.py'
        data=(study.parents[1]/path).read_bytes()
        copy='pilot-package/models/'+path.split('products/',1)[1]
        other=git(Path(os.environ['KIT']),'show',FREEZE['toolkit']+':'+copy)
        if data!=other:
            yield 'P','kit/'+copy,other.decode(),[(1,'E6')],''
        yield 'P',path,data.decode(),[(1,'E6')],''
    yield unit('C','native-performance-recovery/cs/CsvBook.cs',(1,'E6'))
    yield unit('J','native-performance-recovery/jl/csvbook.jl',(1,'E6'))


def extra_sources(study):
    def unit(route,file,*ranges):
        return route,file,(study/file).read_text(),ranges,''
    yield from toolkit_sources()
    yield from csv_sources(study)
    yield unit('P','platform-choice/poc7/incumbent.py',(1,'I'),(23,'X'),(31,'I'),(39,'E8'),
               (49,'X'),(69,'E8'),(79,'I'),(109,'X'),(116,'I'),(118,'X'),(122,'E8'),(128,'E1'),(149,'I'),
               ("if action=='import-stock':",'X'),('elif wide:','I'),("log=(build/'compile.log')",'E8'),
               ("folder=work/'runs'/",'I'),('if controls.digest(identity)!=','E8'),
               ('import numpy as np','X'),('if csv_input is not None:','E8'),
               ("result['timing']['process_s']",'X'))
    yield unit('P','verified/oracle.py',(1,'E6'),(37,'X'))
    yield unit('P','verified/experiment.py',(1,'I'),(21,'E8'),(34,'I'),(42,'X'),
               (47,'E1'),(63,'X'),(66,'I'),(78,'E8'),(88,'X'))
    yield unit('P','gpu-pilot/backends/cpp/host/common.h',(1,'I'),(83,'E6'),(158,'E7'),
               (197,'I'),(233,'E7'),(239,'I'),(249,'X'))
    yield unit('P','gpu-pilot/backends/cpp/host/json.h',(1,'I'))
    yield unit('C','native-performance-recovery/cs/Query.cs',(1,'I'),('string revision =','E8'),
               ('void Probe(PolicyProjection','E4'),('using var keys =','E2'),
               ('for (int repeat =','E4'),('Console.WriteLine(Json(new { stage','X'))
    # Edits embedded in these helpers are harness inputs. Charge the source
    # extraction and drift checks separately, even in a fixture-only file.
    yield unit('C','native-performance-recovery/cs/Models.cs',(1,'E8'),(15,'X'))
    yield unit('J','native-performance-recovery/jl/changes.jl',(1,'X'),(18,'E1'),(25,'X'))
    yield unit('P','platform-choice/p/resident.py',(1,'I'),('book = STUDY','E6'),('model = mx.new_model()','E8'),
               ('def series(','E7'),('def edit(','E8'),('for line in sys.stdin:','I'),
               ("if op in ('lag',",'E8'),("elif op == 'series':",'E7'),("elif op == 'trace':",'X'),("elif op != 'query':",'I'))
    yield unit('C','platform-choice/cs/Resident.cs',(1,'I'),(13,'X'),(21,'E8'),(29,'E4'),
               (36,'E7'),(43,'E8'),('while (Console.ReadLine()','I'),
               ('case "trace":','X'),('case "series":','E7'),('default: throw new ArgumentException(op)','I'),
               ('reply["revision"] =','E8'),('reply["peak_kib"] =','I'))
    yield unit('J','platform-choice/jl/resident.jl',(1,'E4'),(13,'E7'),('elseif op == "trace"','X'),(38,'I'),
               ('file = "models/va.jl"','E8'),('catch err','I'))
    yield unit('J','platform-choice/jl/resident.py',(1,'I'),('if (op not in','E8'),('print(op, value','I'))
    yield unit('PCJ','platform-choice/poc7/interrupt.py',(1,'I'),('def probe(','X'))


def dependencies(study,dest):
    """Report separate sensitivity bounds. No guessed owner enters the audited total."""
    rows=[]
    included={spec[2]:stage for stage,(_,spec,_) in IMPORTS.items()}
    for item in csv.DictReader((dest/'runtime.csv').read_text().splitlines()):
        repo,revision=(Path(os.environ['KIT']),FREEZE['toolkit']) if item['path'].startswith('pilot/') else (study,FREEZE['base'])
        name=item['path'] if item['path'].startswith('pilot/') else 'devnotes/platform-study/'+item['path']
        data=git(repo,'show',revision+':'+name)
        if hashlib.sha256(data).hexdigest()!=item['sha256'] or revision!=item['revision']:
            raise ValueError('stale runtime receipt '+name)
        rows.append((item['route'],'kit' if repo!=study else 'lifelib',revision,name,item['sha256'],
                     len(data),len(data.splitlines()),
                     'charged at origin' if name in included else 'historical release only',
                     'included as '+included[name] if name in included else 'trace loaded runtime before retaining'))
    if len({r[3] for r in rows})!=8:
        raise ValueError('missing or duplicate historical runtime')
    # Replay additionally pins the GPU backend runtime and three policy
    # declarations outside the historical runtime inventory.
    historical={r[3] for r in rows}
    for stage,(route,(repo,pin,name),_) in IMPORTS.items():
        if name not in historical:
            data=git(repo or Path(os.environ['KIT']),'show',pin+':'+name)
            rows.append((route,'lifelib' if repo else 'kit',pin,name,hashlib.sha256(data).hexdigest(),
                         len(data),len(data.splitlines()),'charged at origin','included as '+stage))
    # Never infer public-package ownership from the name of a project fork.
    # Use immutable blobs from the isolated setup, ignoring editable build outputs.
    for name,pin in PINS.items():
        repo=dest/'inc/src'/name
        if name!='lifelib' and not (repo/'.git').exists():
            rows.append(('P',name,pin,'','','','','unavailable','run incumbent setup'))
            continue
        if name!='lifelib' and git(repo,'rev-parse','HEAD').decode().strip()!=pin:
            raise ValueError('wrong dependency revision '+name)
        if name=='lifelib':
            paths=['lifelib/libraries/uslib/products/'+d+'/spec_sec.py' for d in
                   ('fixed_deferred_annuity','guaranteed_ul','variable_annuity')]
            reason='review manual cache domains as A or E3'
        else:
            prefix=name.replace('-','_')
            entries=git(repo,'ls-tree','-r','--name-only',pin,'--',prefix).decode().splitlines()
            paths=[p for p in entries if Path(p).suffix in {'.py','.pxd','.pyx','.h','.c','.cpp'}
                   and not {'tests','testing','__pycache__'}.intersection(Path(p).parts)]
            reason='compare clean upstream build and establish fork ownership'
        if not paths:
            raise ValueError('empty dependency inventory '+name)
        for path in paths:
            # The pinned lifelib library is extracted from this checkout, not a clone.
            data=git(study if name=='lifelib' else repo,'show',pin+':'+path)
            if repo.exists() and (repo/path).read_bytes()!=data:
                raise ValueError('staged dependency drift '+path)
            rows.append(('P',name,pin,path,hashlib.sha256(data).hexdigest(),len(data),len(data.splitlines()),
                         'ownership pending',reason))
    with (dest/'cost_dependencies.csv').open('w',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(['route','repo','revision','path','sha256','bytes','physical_ceiling','status','resolution'])
        writer.writerows(rows)
    return rows


def obligations(files):
    """Count obligations once per union, independent of duplicated implementations."""
    with (HERE/'cost_rules.csv').open() as stream:
        rules=list(csv.DictReader(stream))
    if not rules or len({r['id'] for r in rules})!=len(rules):
        raise ValueError('missing or duplicate reviewed rule')
    for rule in rules:
        if rule['routes']!=''.join(r for r in 'PCJ' if rule[r]):
            raise ValueError('rule consumer mismatch '+rule['id'])
        if not (HERE/rule['evidence']).is_file():
            raise ValueError('missing evidence '+rule['id'])
        for route in rule['routes']:
            path,anchor=rule[route].split('#',1)
            consumers,text=files[path]
            if route not in consumers or not anchor or anchor not in text:
                raise ValueError('stale rule site '+rule[route])
    return rules
