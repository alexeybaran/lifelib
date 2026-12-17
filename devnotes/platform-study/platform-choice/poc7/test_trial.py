import unittest
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p'))
from normalize import normalize
from performance import schedule, summarize, prefer_smaller
import manifest


class Checks(unittest.TestCase):
    def test_calendar(self):
        for scan in [False,True]:
            src = {'is_wd_year':'def is_wd_year(t):\n' + (
                '    for x in range(12): return True' if scan else '    return is_wd_taken(t)'),
                'f':'''def f(t):
    if not is_anniv(t) or policy_year(t) == 1:
        return is_wd_year(t)
    return is_wd_year(t)'''}
            out = normalize(src)['f']
            self.assertEqual(out.count('anniv_mth(t)'),int(scan))
            self.assertTrue(out.endswith('return is_wd_year(t)'))

    def test_matrix(self):
        self.assertEqual(len(manifest.checks),366)
        self.assertEqual(sum(r['workers']==8 for r in manifest.timing),18)
        self.assertEqual(manifest.product('U1'),'myga')
        self.assertEqual(manifest.product('U2'),'va')

    def test_pairs(self):
        def run(times):
            return dict(runs_s=times,outputs=['x']*3,verified_output='x',
                        artifact='a',verified_artifact='a',flags=0)
        pairs=[dict(block=x['block'],order=x['order']['C'],H=run([4,2,6]),F=run([3,5,1]))
               for x in schedule(True)]
        stats=summarize(pairs)
        self.assertEqual(stats['lower'],2)
        self.assertEqual(stats['first'],4/3)
        self.assertEqual(stats['warm_median'],4/3)
        for group in (pairs[:-1],pairs[:-1]+pairs[:1]):
            with self.assertRaises(ValueError):
                summarize(group)
        for k,v in [('outputs',['x','x','y']),('artifact','stale'),('flags',1)]:
            bad=deepcopy(pairs)
            bad[0]['F'][k]=v
            with self.assertRaises(ValueError):
                summarize(bad)

    def test_preference(self):
        self.assertFalse(prefer_smaller([.99]*30,[1]*30))
        self.assertFalse(prefer_smaller([1]*30,[1.01]*29+[1.03]))
        self.assertTrue(prefer_smaller([1]*30,[1.02]*30))
        self.assertFalse(prefer_smaller([1]*29,[1]*29))

class Integrity(unittest.TestCase):
    def test_artifacts(self):
        import json
        import tempfile
        from run import identity, verify_identity
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            for name in ('effective.json','pilot','va.json','model.h'):
                (folder/name).write_bytes(b'original')
            (folder/'identity.json').write_text(json.dumps(identity(folder,'va')))
            verify_identity(folder,'va')
            for name in ('effective.json','pilot','va.json','model.h'):
                (folder/name).write_bytes(b'stale')
                with self.assertRaisesRegex(ValueError,'stale'):
                    verify_identity(folder,'va')
                (folder/name).write_bytes(b'original')

class Grid(unittest.TestCase):
    def test_incomplete_and_duplicate(self):
        from performance import results
        grid=manifest.timing
        self.assertEqual(len(results(grid,[])),90)
        for bad in (grid[:-1], grid[:-1]+grid[:1]):
            with self.assertRaises(ValueError):
                results(bad,[])
        pair=dict(grid[0],block=0)
        for bad in (dict(pair,fields=13),dict(pair,product='va'),dict(pair,floor=.90)):
            with self.assertRaises(ValueError):
                results(grid,[bad])
        with self.assertRaises(ValueError):
            results(grid,[pair,pair])

class Ownership(unittest.TestCase):
    def test_shared_and_owned(self):
        from ownership import reconcile,credit
        for language in ('py','cs','jl'):
            for planner in ('planner','adapter'):
                files={planner:range(1,121),language:range(1,31),'fixture':range(1,901)}
                spans=[dict(source=name,first=1,last=len(lines),role='D' if name=='fixture' else 'E3',
                            owner='study',routes='PCJ',rules=['time']) for name,lines in files.items()]
                totals=reconcile(files,spans,'PCJ')
                for result in totals.values():
                    self.assertEqual(result['E'],150)
                    self.assertEqual(result['rules'],1)
                for bad in (spans[:-1],spans+spans[:1],[dict(spans[0],owner='')]+spans[1:]):
                    with self.assertRaises(ValueError):
                        reconcile(files,bad,'PCJ')
                after=reconcile(files,[dict(spans[0],role='I')]+spans[1:],'PCJ')
                with self.assertRaises(ValueError):
                    credit(totals['P'],after['P'],0)

class Instrumentation(unittest.TestCase):
    def test_native_passes(self):
        import shutil
        import tempfile
        from instrument import instrument
        native=Path(__file__).resolve().parents[2]/'native-performance-recovery'
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            for name in ('cs/Timing.cs','jl/main.jl'):
                (folder/name).parent.mkdir()
                shutil.copyfile(native/name,folder/name)
            instrument(folder)
            cs=(folder/'cs/Timing.cs').read_text()
            jl=(folder/'jl/main.jl').read_text()
            self.assertIn('SequenceEqual(packed)',cs)
            self.assertIn('outputs[pass]',cs)
            self.assertIn('new double[3]',cs)
            self.assertIn('first.value == pass.value',jl)
            self.assertIn('for _ in 1:3]',jl)

class Peers(unittest.TestCase):
    def test_tie_and_reversal(self):
        import numpy as np
        from performance import peer_ratios
        point,intervals=peer_ratios([[[2,1,2]]*20,[[2,2,1]]*20])
        np.testing.assert_array_equal(point,[[1,1,.5],[1,.5,1]])
        for endpoint in intervals:
            np.testing.assert_array_equal(endpoint,point)

    def test_no_nan_preference(self):
        self.assertFalse(prefer_smaller([1]*29+[float('nan')],[1]*30))

class Campaign(unittest.TestCase):
    def test_orders(self):
        import campaign
        from collections import Counter
        for confirm,blocks in [(False,6),(True,20)]:
            plan=list(campaign.ordered(manifest.timing,confirm))
            self.assertEqual(len(plan),90*blocks)
            self.assertEqual(len(set(map(campaign.key,plan))),90*blocks)
            for spec in manifest.timing:
                seq=[p for p in plan if all(p[k]==v for k,v in spec.items())]
                self.assertEqual(Counter(p['order'] for p in seq),{'HF':blocks//2,'FH':blocks//2})
            for i in range(0,len(plan),3):
                self.assertEqual({p['route'] for p in plan[i:i+3]},set('PCJ'))
                self.assertEqual(len({(p['case'],p['mode'],p['workers'],p['block']) for p in plan[i:i+3]}),1)

    def test_parser(self):
        from ledger import code_lines
        samples={
            'py':('"""module"""\nx = "# not comment"\n# test\n', {2}),
            'cs':('/* comment\ncontinued */\nclass Test { string s="//"; }\n/// end\n',{3}),
            'cpp':('// line\nconst char *v = "/* rule */";\n/* end */\n',{2}),
            'jl':('"""docs"""\nf(x) = "# rule"\n#= block\nend =#\n',{2}),
        }
        for language,(text,lines) in samples.items():
            self.assertEqual(code_lines(text,language),lines)
        self.assertEqual(code_lines('def x():\n    """docs"""; return 1\n','py'),{1,2})

    def test_control_edit(self):
        import json
        import loops
        from copy import deepcopy
        for model,case in [('ulsg','S-fee'),('myga','myga-transfer')]:
            plan=json.loads((loops.STUDY/f'gpu-pilot/backends/schedule/{model}.json').read_text())
            original=deepcopy(plan)
            loops.amend(plan,case)
            idx=next(i for i,c in enumerate(plan['month']['cells']) if c['name']=='expenses')
            ret=plan['month']['cells'][idx]['stmts'][-1]['else'][-1]
            self.assertEqual(ret['x']['op'],'add')
            if case=='S-fee':
                self.assertEqual(ret['x']['b']['c']['a']['name'],'grace_mth')
            ret['x']=ret['x']['a']
            self.assertEqual(plan,original)

class Selection(unittest.TestCase):
    def test_scoring(self):
        import selection as s
        self.assertEqual(s.size_award({'C':3000,'J':4500}),{'C':15,'J':10})
        self.assertEqual(s.size_award({'C':0,'J':4500}),{'C':15,'J':0})
        with self.assertRaises(ValueError):
            s.size_award({'P':None})
        self.assertEqual(s.interactive([[t]*5 for _,t in s.TARGETS]),15)
        self.assertEqual(s.interactive([[2*t]*5 for _,t in s.TARGETS]),7.5)
        for weights in s.performance.RULES['weights'].values():
            self.assertEqual(s.weighted(s.MAXIMA,weights),100)
        self.assertEqual(s.crossover([25,0,0,0,0,0],[0,20,15,20,10,10]),50)
        self.assertEqual(s.decisions([],[],[],{'C':{'gates':{'G1':False}}}),({},{}))
        rows=[dict(x,status='pass') for x in manifest.checks]
        bench=[dict(x,status='confirmed',lower=1,pairs=20) for x in manifest.timing]
        packet={'C':{'gates':dict.fromkeys(['G1','G2','G3','G4'],True)}}
        self.assertEqual(s.decisions(rows,bench,[],packet),({},{}))
        for row in rows:
            if row['expected']=='reject':
                row['status']='refused'
        for row in bench:
            row['lower']=.99
        self.assertEqual(s.decisions(rows,bench,[],packet),({},{}))

class PositionDomain(unittest.TestCase):
    def test_width(self):
        import numpy as np
        import shutil
        import tempfile
        from bookcheck import positions
        source=Path(__file__).resolve().parents[2]/'round2/va-inputs'
        with tempfile.TemporaryDirectory() as folder:
            book=Path(folder)/'book'
            shutil.copytree(source,book)
            positions(book)
            path=book/'data/fund_sub_count.bin'
            data=np.fromfile(path,'<i8')
            data[1]=10
            data.tofile(path)
            with self.assertRaisesRegex(ValueError,'unsupported subaccount width'):
                positions(book)


class StageLockTest(unittest.TestCase):
    def test_julia_stage_cannot_move_during_timing(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import nativebench
        with tempfile.TemporaryDirectory() as work:
            args=(Path(work),'myga-base','cpu',1)
            def in_flight(*unused):
                with self.assertRaises(BlockingIOError):
                    nativebench.julia(*args)
            with patch.object(nativebench,'_julia',in_flight):
                nativebench.julia(*args,n=11200)

    def test_primary_report_cannot_move_during_verification(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import trial
        with tempfile.TemporaryDirectory() as work:
            args=(Path(work),'J','new4-2','cpu',False)
            def in_flight(*unused):
                with self.assertRaises(BlockingIOError):
                    trial.execute(*args)
            with patch.object(trial,'_execute',in_flight):
                trial.execute(*args)
