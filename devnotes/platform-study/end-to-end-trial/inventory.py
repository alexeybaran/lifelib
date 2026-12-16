"""Count physical lines in the complete included files. Definition-site counts are syntactic."""
import ast,hashlib,json,re
from pathlib import Path
from collections import defaultdict
groups={
 'cs:compiler':['cs/Compiler.cs','cs/Runtime.cs'],
 'cs:runner':['cs/Program.cs','cs/Timing.cs','../native-study/cs/InputBook.cs'],
 'cs:model':['cs/Models.cs','../native-study/cs/models/*.cs'],
 'cs:prior':['../native-study/cs/'+n+'.cs' for n in ('Compiler','TemporalSchedule','FastMonthEmitter','LoopCache','Projection')],
 'jl:compiler':['jl/bind.jl','jl/main.jl','../native-study/julia/NativeCells.jl','../native-study/julia/NativeLoop.jl','../native-study/julia/TemporalSchedule.jl','../native-study/julia/StaticDevice.jl'],
 'jl:model':['jl/changes.jl','../native-study/julia/models/*.jl','../authoring-trial/jl/annual.jl'],
 'jl:timing':['jl/timing.jl'],
 'jl:tests':['jl/diagnostics.jl'],
 'cs:operations':['cs/*.sh','cs/*.csproj'],
 'jl:operations':['jl/*.sh','julia-isolated.sh'],
 'common:orchestration':['*.py','campaign.sh','replay.sh'],
 'common:evaluator':['eval/*.py','eval/*.sh'],
 'common:prior':['../authoring-trial/lower.py','../authoring-trial/py/bind.py','../authoring-trial/*/route.py','../authoring-trial/jl/capture.jl','../authoring-trial/cs/Program.cs']}
for group,patterns in groups.items():
    files={}
    for pattern in patterns:
        for path in sorted(Path('.').glob(pattern)):
            s=path.read_text()
            if path.suffix=='.py':
                definitions=sum(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) for n in ast.walk(ast.parse(s)))
            elif path.suffix=='.cs':
                definitions=len(re.findall(r'(?m)^\s*(?:(?:private|public|protected|internal|static|abstract|override|sealed|virtual|async|unsafe)\s+)+[\w<>,?\[\]]+\s+\w+\s*\(',s))
            elif path.suffix=='.jl':
                definitions=len(re.findall(r'(?m)^\s*(?:@\w+\s+)?(?:function|macro)\s+',s))
            else: definitions=None
            files[str(path)]=dict(lines=len(s.splitlines()),definition_sites=definitions,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    print(json.dumps(dict(group=group,lines=sum(f['lines'] for f in files.values()),sites=sum(f['definition_sites'] or 0 for f in files.values()),files=files)))
