"""Cross-product diagnostic integrity. Run without the original scratch directory."""
import copy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import handover
import wide_screen as screen


class CrossProduct(unittest.TestCase):
    def test_published_tables(self):
        for folder in (screen.HERE/'evidence').glob('cross-*'):
            with self.subTest(folder=folder.name):
                self.assertEqual(screen.table(folder/'pairs.jsonl'),(folder/'results.md').read_text())

    def test_mutated_evidence(self):
        original=next(r for r in screen.load(screen.HERE/'evidence/cross-compact/pairs.jsonl')
                      if r['case']=='ulsg-base')
        for field in ('fields','order_count','source','width','schedule','control','candidate'):
            row=copy.deepcopy(original)
            if field=='fields':
                row['fields']+=1
            if field=='order_count':
                row['H']['runs_s'].pop()
            if field=='source':
                row['source']='0'*64
            if field=='width':
                row['validation']['checked']['values']-=1
            if field=='schedule':
                row['F']['worker']['handover'][0]['runs']-=1
            if field in ('control','candidate'):
                side=row['H' if field=='control' else 'F']
                side['artifact']=side['verified_artifact']='0'*64
            with self.subTest(field=field),self.assertRaises(ValueError):
                screen.verify(row)

    def test_julia_stage_records_recovery(self):
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            for name in ('main.jl','NativeCells.jl'):
                (folder/name).write_bytes((handover.STUDY/'native-performance-recovery/jl'/name).read_bytes())
            with patch.object(handover,'source',return_value=b'module Cells\nend'), patch.dict(
                    os.environ,POC7_REPORT_MODE='cpu',POC7_WIDE='1',POC7_COMPACT='1'):
                handover.stage('jl',folder)
            text=(folder/'main.jl').read_text()
            self.assertEqual(text.count('const POC7_WIDE = true'),1)
            self.assertEqual(text.count('hasproperty(p, :recoveries)'),1)

    def test_interrupted_sessions(self):
        rows=list(screen.load(screen.HERE/'evidence/interruption.jsonl'))
        self.assertEqual(sorted(r['route'] for r in rows),['C','J','P'])
        self.assertEqual(len({r['control_sha256'] for r in rows}),1)
        for row in rows:
            self.assertEqual((row['policies'],row['months']),(23,735))
            self.assertEqual(len(set(row['sessions'])),2)
            self.assertEqual(row['original'],row['restored'])
            self.assertNotEqual(row['original'],row['changed'])
            self.assertTrue(row['invalid'])
            self.assertEqual((row['cancelled'],row['cancelled_after']),('cancelled',1))
            self.assertEqual(row['status'],'pass')

    def test_base_artifacts(self):
        import wide_proofs
        rows=list(screen.load(screen.HERE/'evidence/wide-base.jsonl'))
        self.assertEqual(wide_proofs.audit(rows),18)
        for missing in (rows[1:],rows+[rows[0]]):
            with self.assertRaises((ValueError,KeyError)):
                wide_proofs.audit(missing)
        for name in ('source','oracle','shape','schedule'):
            altered=copy.deepcopy(rows)
            r=next(r for r in altered if r['route']=='J' and r['mode']=='cpu')
            if name=='source':
                r['source']='0'*64
            elif name=='oracle':
                r['full']['oracle']='0'*64
            elif name=='shape':
                r['validation']['checked']['values']-=1
            else:
                r['full']['audit']['demand_cell_methods']=1
            with self.assertRaises(ValueError):
                wide_proofs.audit(altered)

    def test_isolated_campaign(self):
        import campaign
        from unittest.mock import Mock
        original=next(r for r in screen.load(screen.HERE/'evidence/cross-wide/pairs.jsonl')
                      if r['route']=='C' and r['mode']=='cpu' and not r.get('error'))
        root=Path('/scratch/wide-handover')
        with patch.dict(os.environ,POC7_WIDE='1'), patch('migration.verify_mode'), \
             patch('migration.verify_backend'), patch('wide_screen.shipped',return_value=original['validation']), \
             patch.object(campaign,'dispatch',Mock(return_value=original['F'])) as run:
            campaign.timed_side(root,original,'H')
            run.assert_called_once_with(root.parent,original,'H')
            campaign.timed_side(root,original,'F')
            run.assert_called_with(root,original,'F')
            run.return_value=copy.deepcopy(original['F'])
            run.return_value['worker']['handover'][0]['fallbacks']=1
            with self.assertRaises(ValueError):
                campaign.timed_side(root,original,'F')
            run.return_value=dict(original['F'],artifact='0'*64)
            with self.assertRaises(ValueError):
                campaign.timed_side(root,original,'F')

    def test_all_revisions(self):
        import wide_proofs
        rows=list(screen.load(screen.HERE/'evidence/wide-all.jsonl'))
        self.assertEqual(wide_proofs.audit(rows,edited=True),36)
        self.assertEqual({r['backend'] for r in rows if 'backend' in r},{'PilotCoreSpace'})
        for route in 'PCJ':
            checks=[r['validation']['checked'] for r in rows if r['route']==route]
            self.assertEqual(sum(r['values'] for r in checks),2272320)
            self.assertEqual(sum(r['strict_errors'] for r in checks),0)
