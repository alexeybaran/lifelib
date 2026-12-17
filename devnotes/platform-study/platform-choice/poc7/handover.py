"""Inject only model-independent source from immutable handover revisions."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
STUDY=HERE.parents[1]
KIT=json.loads((HERE/'freeze.json').read_text())['toolkit']
LOOP='0925d0bcbf2df6463226c3f0ef8d5129e7c94c1c'
CS={'GapR.cs':(STUDY,LOOP,'devnotes/platform-study/gpu-pilot/backends/dotnet/src/R.cs'),
    'Toolkit.cs':(None,KIT,'pilot/dotnet/src/Runtime/Runtime.cs'),
    'Util.cs':(None,KIT,'pilot/dotnet/src/Runtime/Util.cs')}
JL=(None,KIT,'pilot/julia/src/Cells.jl')


def source(repo,pin,name):
    return subprocess.check_output(['git','-C',str(repo or os.environ['KIT']),'show',pin+':'+name])


def stage(lang,dest):
    records=[]
    def load(spec):
        data=source(*spec)
        records.append(dict(path=spec[2],revision=spec[1],sha256=hashlib.sha256(data).hexdigest()))
        return data
    if lang=='cs':
        for name,spec in CS.items():
            (dest/name).write_bytes(load(spec))
    elif lang=='jl':
        file=dest/'NativeCells.jl'
        text=file.read_bytes()
        marker=b'# POC7_PILOT_CELLS'
        if text.count(marker)!=1:
            raise ValueError('missing or ambiguous PilotCore insertion point')
        file.write_bytes(text.replace(marker,load(JL)))
        main=dest/'main.jl'
        body=main.read_text()
        # A worker owns one contiguous slice. The assignment sink preserves
        # policy order and drops only contributions from zero padding.
        anchor='function cyclic!(f, workers, months, q, n, policies)'
        sink=(HERE/'j_experiment_sum.jl').read_text()
        for old,new in ((anchor,sink+'\n'+anchor),
                        ('values = zeros(months, q, 1)','values = WorkerTotals(partials, worker)'),
                        ('            fill!(values, 0.0)\n',''),
                        ('            @views partials[:, :, worker] .+= values[:, :, 1]\n','')):
            if body.count(old)!=1:
                raise ValueError('Julia reduction anchor changed '+old)
            body=body.replace(old,new)
        if os.environ.get('POC7_INTERIOR')=='1':
            for old,new in (('partials = zeros(months, q, count)','partials = zeros(q, months, count)'),
                            ('values = WorkerTotals(partials, worker)','values = MonthlyTotals(partials, worker)'),
                            ('return dropdims(sum(partials; dims=3); dims=3)',
                             'return permutedims(dropdims(sum(partials; dims=3); dims=3))')):
                if body.count(old)!=1:
                    raise ValueError('Julia monthly totals anchor changed '+old)
                body=body.replace(old,new)
            if os.environ.get('POC7_DENSE')=='1':
                body='const POC7_DENSE = true\n'+body
            if os.environ.get('POC7_RANGE')=='1':
                body='const POC7_RANGE = true\n'+body
            body='const POC7_INTERIOR = true\n'+body
        mode=os.environ.get('POC7_REPORT_MODE')
        if os.environ.get('POC7_PILOT_SPACE')=='1' and mode!='cpu':
            anchor='include("loop.jl")'
            build='recursive=mode == "recursive"'
            factory="""        code = make_report(m, continuous, discrete)
        make_policy = () -> NativeCells.Policy(data, assumptions, 0, m.SCALAR_COUNTS, m.INDEXED_COUNTS, months)"""
            if any(body.count(k)!=1 for k in (anchor,build,factory)):
                raise ValueError('PilotCore report anchor changed')
            body=body.replace(build,'recursive=mode == "recursive" && action == "query"')
            body=body.replace(factory,'        code, make_policy = space_report(m, continuous, discrete, data, assumptions, months)')
            body=body.replace(anchor,anchor+'\nconst POC7_PILOT_SPACE = true\n'+(HERE/'pilot_space.jl').read_text())
            if os.environ.get('POC7_FULL_MEMO')=='1':
                if body.count('cells.INLINE_LIMIT[] = 2')!=1:
                    raise ValueError('PilotCore cache anchor changed')
                body=body.replace('cells.INLINE_LIMIT[] = 2','cells.INLINE_LIMIT[] = 0')
        if os.environ.get('POC7_COMPACT')=='1' and mode!='recursive':
            body='const POC7_COMPACT = true\n'+body
        if os.environ.get('POC7_WIDE')=='1':
            if os.environ.get('POC7_TURBO')=='1':
                if os.environ.get('POC7_VA22')=='1':
                    if os.environ.get('POC7_FLUSH')=='1':
                        body='const POC7_FLUSH = true\n'+body
                    body='const POC7_VA22 = true\n'+body
                body='const POC7_TURBO = true\n'+body
            body='const POC7_WIDE = true\n'+body
            mark=r'",\"artifact_sha256\":\"", identity, "\",\"output_sha256\":\"",'
            if body.count(mark)!=1:
                raise ValueError('missing Julia timing identity')
            body=body.replace(mark,r'",\"recoveries\":", sum(p -> hasproperty(p, :recoveries) ? p.recoveries : 0, workers), '+mark)
        main.write_text('const POC7_HANDOVER = true\n'+body)
    else:
        raise ValueError(lang)
    (dest/'handover.json').write_text(json.dumps(records,indent=2)+'\n')


if __name__=='__main__':
    stage(sys.argv[1],Path(sys.argv[2]))
