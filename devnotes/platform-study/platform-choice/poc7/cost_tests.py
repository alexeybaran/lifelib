"""Run with python -m unittest cost_tests after the standard audit preflight."""
from copy import deepcopy
import csv
import json
import hashlib
import os
from pathlib import Path
import unittest
import tempfile
from unittest.mock import patch

import handover
from cost_handover import verify_staging,IMPORTS,ORACLE_IMPORTS,canonical

import ledger
from cost_tables import summary,phase,digest,origin_path
from cost_sources import toolkit_sources


class Scope(unittest.TestCase):
    def test_formatting(self):
        for lang,text,sloc in [
            ('cpp','// ignore\nstruct Bank\n{\n int epoch;\n};\n',{2,4}),
            ('cs','/// ignore\nclass Bank\n{\n string rule = "// live";\n}\n',{2,4}),
            ('jl','"ignore"\nfunction f()\n return "# live"\nend\n',{2,3}),
            ('sh','#!/bin/bash\nif true; then\n echo "# live" # ignore\nfi\n',{2,3}),
            ('py','"""ignore"""\nrule = (\n "# live"\n)\n',{2,3}),
        ]:
            with self.subTest(lang=lang):
                occupied,normalized,tokens=ledger.measures(text,lang)
                self.assertEqual(normalized,sloc)
                self.assertTrue(occupied>normalized)
                self.assertNotIn(1,tokens)
                self.assertGreater(sum(tokens.values()),len(normalized))

    def test_phase(self):
        self.assertEqual(phase('cs/RecursiveEmitter.cs','E4',125),'compiler')
        self.assertEqual(phase('cs/Runtime.cs','E4',54),'runtime')
        self.assertEqual(phase('jl/NativeCells.jl','E4',227),'runtime')
        self.assertEqual(phase('jl/NativeCells.jl','E4',339),'compiler')
        self.assertEqual(phase('cs/RecursiveHot.cs','E4',49),'compiler')
        self.assertEqual(phase('poc7/pilot_space.jl','E4',20),'runtime')
        self.assertEqual(phase('poc7/pilot_space.jl','E4',204),'compiler')
        self.assertEqual(phase('poc7/p_wide.py','E4',44),'compiler')
        self.assertEqual(phase('poc7/p_wide.py','E7',61),'runtime')
        self.assertEqual(phase('scripts/cpp_patch.py','E5',134),'compiler')
        self.assertEqual(phase('jl/loop.jl','E5',329),'runtime')
        self.assertEqual(phase('jl/loop.jl','E5',429),'runtime')
        self.assertEqual(phase('jl/loop.jl','E5',433),'compiler')
        self.assertEqual(phase('jl/loop.jl','E5',457),'compiler')
        self.assertEqual(phase('kit/pilot/julia/src/Cells.jl','E4',482),'compiler')
        self.assertEqual(phase('cs/RecursivePilot.cs','E4',80),'compiler')
        self.assertEqual(phase('cs/PilotSchedule.cs','E5',91),'compiler')
        self.assertEqual(phase('cs/HandoverSchedule.cs','E5',145),'compiler')
        self.assertEqual(phase('poc7/stage_native.jl','E4',47),'compiler')
        self.assertEqual(phase('poc7/stage_native.jl','E5',60),'compiler')
        self.assertEqual(phase('poc7/stage_native_cs.sh','E7',51),'runtime')
        self.assertEqual(phase('jl/NativeCells.jl','E4',112),'runtime')
        self.assertEqual(phase('kit/gather_gen.py','E4',17),'compiler')
        self.assertEqual(phase('gpu-pilot/backends/cpp/pyrt.h','E6',1),'runtime')

    def test_shell_template(self):
        body='int count = 0;\n// skip\ncount++;'
        text=f"replace_timing_anchor 'anchor' '{body}'\n"
        occupied,normalized,tokens=ledger.measures(text,'sh')
        self.assertEqual(occupied,{1,3})
        self.assertEqual(normalized,{1,3})
        self.assertEqual(tokens[3],ledger.measures(body,'cs')[2][3])

    def test_marker(self):
        spec=[(1,'E8'),('bool handover =','E3')]
        self.assertEqual(list(ledger.split_ranges('sample',['// setup','', '  bool handover = true'],spec)),
                         [(1,'E8'),(3,'E3')])
        self.assertEqual(list(ledger.split_ranges('sample',['if x:', '  pass', 'if x:', '  driver=1'],
                                                [('if x:\ndriver=', 'E8', 'C')])), [(3, 'E8', 'C')])
        for bad in ([],['bool handover = true','bool handover = false']):
            with self.assertRaises(ValueError):
                list(ledger.split_ranges('sample',bad,spec))

    def test_joint(self):
        def unit(route,n):
            return dict(route=route,lines=n,sloc=n,tokens=2*n,phase='compiler',component='E3')
        table=[unit('PCJ',120)]+[unit(r,30) for r in 'PCJ']
        tables=summary(table)
        self.assertEqual(tables['PCJ']['E'],210)
        self.assertEqual(tables['PC']['E'],180)
        for route in 'PCJ':
            self.assertEqual(tables[route]['E'],150)
        bad=deepcopy(table)
        bad[0]['phase']=''
        with self.assertRaises(ValueError):
            summary(bad)

    def test_pin(self):
        paths={s[1] for s in toolkit_sources()}
        self.assertEqual(len(paths),5)
        self.assertIn('kit/pilot/incumbent/src/gather_gen.py',paths)

    def test_staged_imports(self):
        def stage(compact=False,**options):
            with tempfile.TemporaryDirectory() as work:
                return verify_staging(ledger.STUDY,Path(work),compact,**options)
        copies=stage()
        self.assertEqual(copies,stage(compact=True))
        self.assertEqual(set(copies),{canonical(spec) for _,spec,_ in ORACLE_IMPORTS.values()})
        self.assertEqual(len(copies),4)
        for mode in ('cpu','recursive'):
            for options in (dict(memo=True),dict(wide=True),dict(wide=True,turbo=True),
                            dict(wide=True,turbo=True,reuse=True),dict(wide=True,reuse=True)):
                self.assertEqual(copies,stage(True,mode=mode,**options))
        actual=handover.stage
        def tamper(lang,path):
            actual(lang,path)
            if lang=='jl':
                with (path/'NativeCells.jl').open('a') as stream:
                    stream.write('injected = true')
        with patch.object(handover,'stage',tamper), self.assertRaisesRegex(ValueError,'different staged source'):
            stage()

        def drop_space(lang,path):
            actual(lang,path)
            if lang=='jl':
                main=path/'main.jl'
                main.write_text(main.read_text().replace('const POC7_PILOT_SPACE = true',''))
        with patch.object(handover,'stage',drop_space), self.assertRaisesRegex(ValueError,'space adapter'):
            stage(compact=True)

        with patch.object(handover,'stage',drop_space), self.assertRaisesRegex(ValueError,'space adapter'):
            stage(True,wide=True,mode='recursive')

        def inject(lang,path):
            actual(lang,path)
            if lang=='cs':
                (path/'Unclassified.cs').write_text('class Extra {}')
        with patch.object(handover,'stage',inject), self.assertRaisesRegex(ValueError,'unexpected staged files'):
            stage()

    def test_native_replay(self):
        here=Path(__file__).resolve().parent
        stage=(here/'stage_replay.jl').read_text()
        self.assertIn('enabled("REPLAY") && include("stage_replay.jl")',(here/'stage_native.jl').read_text())
        self.assertIn('replay_main(body, revision, kit)',(here/'stage_native.jl').read_text())
        runtime=IMPORTS['runtime.jl'][1]
        for marker in (runtime[1],runtime[2],hashlib.sha256(handover.source(*runtime)).hexdigest(),
                       'pilot/julia/src/proj_driver.jl','pilot/julia/src/ModelIO.jl',
                       '# a quantity =','Inputs of a book:','function select_policies',
                       'pilot/julia/model/$task.jl','const POLICY_FIELDS =','local_source("replay_driver.jl")'):
            self.assertIn(marker,stage)

    def test_reuse_registry(self):
        here=Path(__file__).resolve().parent
        flags={'CS_MEMO_ROWS':('1',{'rows'}),'POC7_DENSE':('1',{'dense','rows'}),'POC7_RANGE':('1',{'dense','rows'}),'POC7_INTERIOR':('1',{'interior','dense','rows'}),'CS_FAST':('1',{'fast','interior','dense','rows'}),'POC7_FLUSH':('1',{'fast','interior','dense','rows'}),'CS_VA22':('1',{'reuse','split','prefix','fast','interior','dense','rows'}),
               'POC7_VA22':('1',{'reuse','split','prefix','fast','interior','dense','rows'}),
               'CS_PARTITION':('24',{'split','prefix','fast','interior','dense','rows'}),
               'CS_PREFIX':('1',{'prefix','fast','interior','dense','rows'})}
        trial=(here/'trial.py').read_text().split("identity['options']=",1)[1].split('}',1)[0]
        replay=(here/'replay.sh').read_text().splitlines()
        for flag,(value,actions) in flags.items():
            self.assertIn(repr(flag),trial)
            self.assertTrue(any('unset ' in line and flag in line.split() for line in replay))
            setting,=[line for line in replay if 'export ' in line and flag+'='+value in line]
            for action in ('wide','turbo','reuse','split','prefix','fast','interior','dense','rows'):
                self.assertEqual('$action == '+action in setting,action in actions,(flag,action))
        for name in ('campaign.py','migration.py','wide_screen.py'):
            text=(here/name).read_text()
            for action in ('reuse','split','prefix','fast','interior','dense','rows'):
                self.assertIn(repr(action+'-handover'),text,name)

    def test_overlay(self):
        import p_experiment
        from cost_checks import verify_python_staging
        with tempfile.TemporaryDirectory() as work:
            source=verify_python_staging(ledger.STUDY,Path(work))
            self.assertEqual(ledger.STUDY/source,p_experiment.ARCHIVE)
            with patch.object(p_experiment,'ARCHIVE',Path(work)/'cpp_patch.py'), self.assertRaisesRegex(ValueError,'origin'):
                verify_python_staging(ledger.STUDY,Path(work))

    def test_snapshot(self):
        root=Path(os.environ.get('COST_SNAPSHOT',Path(__file__).resolve().parent))
        with (root/'spans.csv').open() as stream:
            rows=list(csv.DictReader(stream))
        for row in rows:
            for field in ('first','last','lines','tokens','sloc'):
                row[field]=int(row[field])
        data=json.loads((root/'cost_totals.json').read_text())
        self.assertEqual(digest(rows),data['sources'])
        for origin,sha in {(r['origin'],r['sha256']) for r in rows if r['repository']=='lifelib'
                           and r['provenance']!='handover' and '#' not in r['origin']}:
            self.assertEqual(hashlib.sha256(origin_path(ledger.STUDY,origin).read_bytes()).hexdigest(),sha,origin)
        from csv_inputs import FOLDERS
        for product,folder in FOLDERS.items():
            source=f'lifelib/libraries/uslib/products/{folder}/{product.upper()}_US_SEC/Data/__init__.py'
            reader='gpu-pilot/backends/cpp/data/'+product+'.cpp'
            for path in (source,reader):
                seen=[r for r in rows if r['origin']==path]
                self.assertEqual({(r['route'],r['component'],r['phase']) for r in seen},
                                 {('P','E6','runtime')},path)
                self.assertEqual(len(seen),1,path)
        imports=[r for r in rows if r['provenance']=='handover']
        self.assertEqual({r['origin'] for r in imports},{canonical(spec) for _,spec,_ in IMPORTS.values()})
        with (root/'cost_dependencies.csv').open() as stream:
            charged=[r for r in csv.DictReader(stream) if r['status']=='charged at origin']
        self.assertEqual(len(charged),len(IMPORTS))
        self.assertEqual({r['sha256'] for r in charged},{r['sha256'] for r in imports})
        for name,role,first,last in [('proj_driver.jl','E7',12,72),('ModelIO.jl','E6',78,89),
                                      ('myga.jl','A',127,127),('va.jl','A',166,166),('unseen.jl','A',118,118)]:
            active=[(r['component'],r['first'],r['last']) for r in imports
                    if r['origin'].endswith('/'+name) and r['component']!='X']
            self.assertEqual(active,[(role,first,last)],name)
        for oracle in ('handover.py','cs_gap_emit.py'):
            self.assertEqual({r['component'] for r in rows if r['origin'].endswith('/'+oracle)},{'X'})
        for name,route in [('RecursiveHot.cs','C'),('RecursiveInline.cs','C'),('pilot_space.jl','J'),
                           ('csv_inputs.py','P'),('csv_worker.py','P'),('csv_mx2cy.py','P'),
                           ('csv_cpp.py','P'),('csv_cpp.h','P'),('CsvBook.cs','C'),('csvbook.jl','J'),
                           ('native_resident.sh','J'),('native_resident.jl','J'),('native_julia.sh','J'),
                           ('stage_native.jl','J'),('NativeEdits.cs','C'),('native_cs.sh','C'),
                           ('stage_native_cs.sh','C')]:
            self.assertEqual({r['route'] for r in rows if r['origin'].endswith('/'+name)},{route})
        self.assertEqual({r['route'] for r in rows if r['origin'].endswith('/native_run.sh')},{'C','J','CJ'})
        for name,marker,role,route in [
            ('RecursiveInline.cs','bool Known(IOperation','E2','C'),
            ('RecursiveInline.cs','if (opaque.Contains(m)','E3','C'),
            ('PilotSchedule.cs','private void EmitPilotSchedule(','E5','C'),
            ('RecursivePilot.cs','private static void EmitCell(','E4','C'),
            ('Compiler.cs','var safe = inline ? RecursiveInline.Prove(','E3','C'),
            ('RecursiveEmitter.cs','private static void AppendDirect(','E4','C'),
            ('HandoverSchedule.cs','private static (int Lag,int Offset)? Retimed(','E3','C'),
            ('HandoverSchedule.cs','private static bool InlineReturn(','E5','C'),
            ('HandoverSchedule.cs','private const string RateCache','E6','C'),
            ('cpp_patch.py','def memo_site(','E5','P'),
            ('p_wide.py','def recursive_stage(','E4','P'),
            ('p_wide.py','def recursive_build(','E8','P'),
            ('p_experiment.py','def transpose(','E7','P'),
            ('loops.py','wide=p_wide.cpp_stage(','I','P'),
            ('pilot_space.jl','function space_captures!','E1','J'),
            ('pilot_space.jl','function replay_math!','E2','J'),
            ('stage_replay.jl','loop_pin =','E8','J'),
            ('replay_driver.jl','function replay_loop(','E7','J'),
            ('native_run.sh','export CS_PILOT_REPLAY=','E8','C'),
            ('Timing.cs','internal InputBook ForPilot(','E6','C'),
            ('Timing.cs','static int Replay(','E7','C'),
            ('loop.jl','function replay_formula(','E2','J'),
            ('pilot_space.jl','function early_read(','E3','J'),
            ('pilot_space.jl','cells.INLINE_LIMIT[] = 2','E4','J'),
            ('loop.jl','resume, save = nothing','E5','J'),
            ('stage_native.jl','if enabled("FULL_MEMO")','E4','J'),
            ('stage_native.jl','if enabled("WIDE")','E5','J'),
            ('stage_native.jl','source = read(`git','E8','J'),
            ('stage_native_cs.sh','stage_runtime_source Toolkit.cs','E8','C'),
            ('stage_native_cs.sh','int stride=System.Numerics.Vector','E7','C'),
            ('stage_native_cs.sh','var seconds=new double','X','C'),
            ('NativeEdits.cs','void Change(','E8','C'),
            ('NativeEdits.cs','if (Starts("V-elif"))','X','C'),
            ('native_run.sh','export CS_HANDOVER=','E8','C'),
            ('native_run.sh','export POC7_PILOT_SPACE=','E8','J'),
            ('native_cs.sh','fingerprint()','E8','C'),
            ('platform-choice/cs/resident.sh','cp "$here"/Resident.cs','E8','C'),
            ('native-performance-recovery/cs/replay.sh','bash "$native_dir/stage_native_cs.sh"','E8','C'),
            ('native-performance-recovery/jl/replay.sh','find . -type f !','E8','J'),
            ('csv_inputs.py','def load(','E6','P'),
            ('csv_mx2cy.py','def identity(','E8','P'),
            ('csv_cpp.py','def _table(','E6','P'),
            ('csv_cpp.h','class Prepared','E6','P'),
            ('CsvBook.cs','static partial void ReadCsv(','E6','C'),
            ('csvbook.jl','function table(','E6','J'),
            ('platform-choice/p/run.py','raw = read_projection(','E6','P'),
            ('platform-choice/p/resident.py','from csv_inputs import load','E6','P'),
            ('native_resident.jl','function request(line)','E2','J'),
            ('native_julia.sh','shopt -s globstar','E8','J'),
            ('Program.cs','if(cases is ["--source",','E8','C'),
            ('Program.cs','if(Environment.GetEnvironmentVariable("CS_NATIVE_WIDTH")','E6','C'),
            ('Query.cs','string source = File.Exists(custom)','E8','C'),
            ('migration.py',"if root.name not in ('wide-handover',",'E8','P'),
            ('p_wide.py','def turbo_gather(','E1','P'),
            ('p_wide.py','reset=[]','E4','P'),
            ('p_wide.py','slots[i] = slots.pop(i-1)','E7','P'),
            ('Compiler.cs','bool turbo = wide','E3','C'),
            ('HandoverSchedule.cs','private HashSet<string> EmitPolicyKeys(','E3','C'),
            ('HandoverSchedule.cs','private bool CanMarkInputFailure(','E2','C'),
            ('HandoverSchedule.cs','bool finite = turbo','E5','C'),
            ('HandoverSchedule.cs','private sealed class MonthPart(','E3','C'),
            ('HandoverSchedule.cs','bool partition = ','E3','C'),
            ('HandoverSchedule.cs','owners[producer].Exports.Add(','E3','C'),
            ('HandoverSchedule.cs','void EmitParts(bool interior)','E5','C'),
            ('ScheduledEmitter.cs','if (handover && Environment.GetEnvironmentVariable("CS_PREFIX")','E3','C'),
            ('ScheduledEmitter.cs','formula = formula.ReplaceNodes(reads,','E5','C'),
            ('ScheduledEmitter.cs','VerifyDomainMethod(method, domain.Clock)','E3','C'),
            ('loop.jl','function leading_guard(','E3','J'),
            ('loop.jl','function direct_guards(','E3','J'),
            ('loop.jl','validated_inputs = turbo','E3','J'),
            ('loop.jl','if validated_inputs && !visiting','E5','J'),
            ('stage_native.jl','if enabled("VA22")','E5','J'),
            ('trial.py',"identity['options']=",'E8','PCJ'),
            ('HandoverSchedule.cs','private static bool InlineBody(','E5','C'),
            ('HandoverSchedule.cs','private Dictionary<string,MethodDeclarationSyntax> PolicyConstants(','E3','C'),
            ('loop.jl','function math_cost(expr)','E3','J'),
            ('pilot_space.jl','function split_selectors(','E3','J'),
            ('pilot_space.jl','function lower(node,env)','E4','J'),
            ('stage_native.jl','if enabled("TURBO")','E5','J'),
            ('interrupt.py','def probe(','X','PCJ'),
            ('Resident.cs','case "pause_portfolio":','E7','C'),
            ('resident.jl','if op == "pause_portfolio"','E7','J'),
            ('platform-choice/p/resident.py',"if op == 'pause_portfolio'",'E7','P'),
            ('RecursiveHot.cs','if (inlineSafe)','E4','C'),
            ('RecursiveEmitter.cs','reserveLookup = $$','E4','C'),
            ('Timing.cs','if (activeVector)','E7','C'),
            ('nativebench.py',"env['CS_REDUCTION']",'I','C'),
            ('nativebench.py','def julia(','E8','J'),
        ]:
            with self.subTest(name=name,marker=marker):
                spans=[r for r in rows if r['origin']==name or r['origin'].endswith('/'+name)]
                path,={r['origin'] for r in spans}
                lines=origin_path(ledger.STUDY,path).read_text().splitlines()
                number,=[i for i,line in enumerate(lines,1) if line.lstrip().startswith(marker)]
                span,=[r for r in spans if r['first']<=number<=r['last']]
                self.assertEqual((span['component'],span['route']),(role,route))
        self.assertEqual(summary(rows),data['groups'])
        self.assertFalse(data['qualified'])
        self.assertNotEqual(digest(rows[:-1]),data['sources'])
        self.assertNotEqual(digest(rows+rows[:1]),data['sources'])
