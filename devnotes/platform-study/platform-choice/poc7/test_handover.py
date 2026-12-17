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
