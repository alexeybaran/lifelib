"""Regression tests for isolated handover builds and evidence."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import handover
import migration


class Handover(unittest.TestCase):
    def test_only_model_independent_sources(self):
        self.assertEqual({name for _,_,name in handover.CS.values()},
            {'devnotes/platform-study/gpu-pilot/backends/dotnet/src/R.cs',
             'pilot/dotnet/src/Runtime/Runtime.cs','pilot/dotnet/src/Runtime/Util.cs'})
        self.assertEqual(handover.JL[2],'pilot/julia/src/Cells.jl')

    def test_julia_stage_rejects_repeated_injection(self):
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            for name in ('main.jl','NativeCells.jl'):
                (folder/name).write_bytes((handover.STUDY/'native-performance-recovery/jl'/name).read_bytes())
            with patch.object(handover,'source',return_value=b'module Cells\nend'):
                handover.stage('jl',folder)
                main=(folder/'main.jl').read_text()
                self.assertIn('values = WorkerTotals(partials, worker)',main)
                self.assertNotIn('partial'+'s[:, :, worker] .+=',main)
                with self.assertRaises(ValueError):
                    handover.stage('jl',folder)

    def test_changed_formula_between_modes(self):
        def report(digest):
            return {'status':'pass','artifacts':{'Source.cs':digest}}
        row=dict(route='C',mode='cpu',case='myga-base')
        with patch.object(migration.c.trial,'inspect',side_effect=[report('one'),report('two')]):
            with self.assertRaises(ValueError):
                migration.verify_mode(Path('.'),row)

    def test_stage_selects_only_requested_lowering(self):
        import os
        for mode in ('cpu','recursive'):
            with tempfile.TemporaryDirectory() as work:
                folder=Path(work)
                for name in ('main.jl','NativeCells.jl'):
                    (folder/name).write_bytes((handover.STUDY/'native-performance-recovery/jl'/name).read_bytes())
                with patch.object(handover,'source',return_value=b'module Cells\nend'), patch.dict(
                        os.environ,POC7_REPORT_MODE=mode,POC7_COMPACT='1',POC7_PILOT_SPACE='1'):
                    handover.stage('jl',folder)
                main=(folder/'main.jl').read_text()
                self.assertEqual('const POC7_COMPACT = true' in main,mode=='cpu')
                self.assertEqual('const POC7_PILOT_SPACE = true' in main,mode=='recursive')

    def test_isolate_pilotcore_cache_setting(self):
        import os
        stages=[]
        for flag in ('0','1'):
            with tempfile.TemporaryDirectory() as work:
                folder=Path(work)
                for name in ('main.jl','NativeCells.jl'):
                    (folder/name).write_bytes((handover.STUDY/'native-performance-recovery/jl'/name).read_bytes())
                with patch.object(handover,'source',return_value=b'module Cells\nend'), patch.dict(
                        os.environ,POC7_REPORT_MODE='recursive',POC7_FULL_MEMO=flag,POC7_PILOT_SPACE='1'):
                    handover.stage('jl',folder)
                stages.append((folder/'main.jl').read_text())
        self.assertIn('cells.INLINE_LIMIT[] = 2',stages[0])
        self.assertEqual(stages[0].replace('cells.INLINE_LIMIT[] = 2','cells.INLINE_LIMIT[] = 0'),stages[1])

    def test_transfer_evidence_rejects_missing_or_changed_pairs(self):
        import json
        import migration_evidence as evidence
        import shutil
        source=Path(__file__).parent/'evidence/compact'
        with tempfile.TemporaryDirectory() as root:
            folder=Path(root)/'compact'
            shutil.copytree(source,folder)
            self.assertEqual(evidence.audit_saved(folder),(14,14,9))
            raw=folder/'transfer.jsonl'
            original=raw.read_text().splitlines()
            for altered in (original[:-1],original+[original[-1]]):
                raw.write_text('\n'.join(altered))
                with self.assertRaises(ValueError):
                    evidence.audit_saved(folder)
            for field in ('artifact','flags','fields','dispatch'):
                row=json.loads(original[0])
                if field=='fields':
                    row['fields']+=1
                elif field=='dispatch':
                    row['F']['worker']['handover']=[]
                elif field=='flags':
                    row['F']['flags']=1
                else:
                    row['F']['artifact']=row['F']['verified_artifact']='0'*64
                raw.write_text('\n'.join([json.dumps(row),*original[1:]]))
                with self.subTest(field=field), self.assertRaises(ValueError):
                    evidence.audit_saved(folder)
