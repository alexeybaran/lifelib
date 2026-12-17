"""Reconcile optional converter inputs with the actual staged bytes."""
import hashlib
import json
from pathlib import Path
import tempfile

import handover

# Raw imported files are kept intact even if only selected methods run.
# A tested removal would be necessary to claim a smaller retained scope.
IMPORTS={
    'Toolkit.cs':('C',handover.CS['Toolkit.cs'],
                  [(1,'E6'),(100,'E4'),(172,'E1'),(190,'E6'),(329,'X'),(354,'E4')]),
    'Util.cs':('C',handover.CS['Util.cs'],
               [(1,'I'),(38,'E6'),(81,'X'),(144,'E7')]),
    'GapR.cs':('C',handover.CS['GapR.cs'],[(1,'E6')]),
    'Cells.jl':('J',handover.JL,[(1,'E4'),(200,'E6'),(233,'E4'),(252,'E3'),
                                 (339,'E4'),(344,'X'),(355,'E1'),(420,'E2'),
                                 (482,'E4'),(560,'E1')]),
}


def canonical(spec):
    repo,_,path=spec
    return 'kit/'+path if repo is None else path.removeprefix('devnotes/platform-study/')


def verify_staging(study,dest):
    """Run the actual stage in a fresh directory. Reject omitted or altered source."""
    receipts={}
    for language in ('cs','jl'):
        tree=dest/language
        tree.mkdir()
        if language=='jl':
            for name in ('NativeCells.jl','main.jl'):
                (tree/name).write_bytes((study/'native-performance-recovery/jl'/name).read_bytes())
        handover.stage(language,tree)
        entries=json.loads((tree/'handover.json').read_text())
        expected=[]
        for name,(route,spec,ranges) in IMPORTS.items():
            if name.split('.')[-1]!=language:
                continue
            path=canonical(spec)
            data=handover.source(*spec)
            expected.append(dict(path=spec[2],revision=spec[1],sha256=hashlib.sha256(data).hexdigest()))
            if language=='cs':
                if (tree/name).read_bytes()!=data:
                    raise ValueError('different staged source '+path)
            else:
                container=(study/'native-performance-recovery/jl/NativeCells.jl').read_bytes()
                if (tree/'NativeCells.jl').read_bytes()!=container.replace(b'# POC7_PILOT_CELLS',data):
                    raise ValueError('different staged source '+path)
                sink=(study/'platform-choice/poc7/j_experiment_sum.jl').read_bytes()
                if not sink or (tree/'main.jl').read_bytes().count(sink)!=1:
                    raise ValueError('missing or duplicate Julia reduction')
            if path in receipts:
                raise ValueError('repeated origin '+path)
            receipts[path]=(route,path,data.decode(),ranges,'')
        if sorted(entries,key=lambda r:r['path'])!=sorted(expected,key=lambda r:r['path']):
            raise ValueError('handover manifest mismatch')
    return receipts


def converter_sources(study):
    with tempfile.TemporaryDirectory() as work:
        sources=verify_staging(study,Path(work))
    yield from sources.values()

    def unit(route,file,*ranges):
        return route,file,(study/file).read_text(),ranges,''
    p='platform-choice/poc7/'
    # A range can restrict its consumers. The common preamble still counts only once
    # across C and J together, and in full for either one on its own.
    yield unit('CJ',p+'handover.py',(1,'E8'),(12,'E8','C'),(16,'E8','J'),(19,'E8'),
               (29,'E8','C'),(32,'E8','J'),(43,'E7','J'),(49,'E8','J'),(53,'E8'))
    yield unit('CJ',p+'nativebench.py',(1,'I'),(18,'I','C'),(27,'E8','C'),(30,'X','C'),
               (39,'I','C'),(65,'X','C'),(70,'E8','C'),(82,'X','C'),(85,'E8','C'),
               (88,'X','C'),(105,'E8','J'),(125,'X','J'),(126,'E8','J'),(128,'X','J'),
               (136,'E8','J'),(139,'X','J'),(151,'E8','J'),(159,'X','J'))
    yield unit('CJ',p+'migration.py',(1,'X'),(13,'E8'),(25,'E8','C'),
               (32,'E8','J'),(39,'E8'),(48,'X'))
    yield unit('C',p+'cs_gap_emit.py',(1,'X'),(75,'E7'),(86,'X'))
    yield unit('J',p+'j_experiment_sum.jl',(1,'E7'))
    yield unit('C','native-performance-recovery/cs/HandoverSchedule.cs',
               (1,'E8'),('private bool BoundPower(','E2'),('public object Append(','E5'),
               ('private const string PowerCache','E6'),('private void EmitHotLoop(','E5'),
               ('var remaining = new int[ordered.Length]','E3'),('int powers = 0','E5'),
               ('var producer = phasesById[int.Parse(before.GetAnnotations(FixedRead)','E3'),
               ('string month = phase.Delay','E5'))
