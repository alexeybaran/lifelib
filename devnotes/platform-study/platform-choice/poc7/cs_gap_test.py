"""Run with python -m unittest cs_gap_test after switching to poc7/."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import cs_gap as gap
from cs_gap_emit import modify, VARIANTS


class Experiments(unittest.TestCase):
    def test_patch_every_variant(self):
        for variant in VARIANTS:
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as directory:
                dest=Path(directory)
                for name in ('Compiler','Timing','ScheduledEmitter','Runtime'):
                    shutil.copy(gap.nativebench.P5/'cs'/(name+'.cs'),dest)
                modify(dest,variant)
                timing=(dest/'Timing.cs').read_text()
                emitter=(dest/'ScheduledEmitter.cs').read_text()
                self.assertIn('if(w.Run(book.Months,',timing)
                self.assertIn('!=ids[r]',timing)
                self.assertIn('if ({error} is {{ }} failure) throw failure;',emitter)
                self.assertIn('catch (Exception ex) when (ex is ArgumentException',emitter)
                self.assertIn('if (month < 0{{guard}})',emitter)
                self.assertEqual('w.Run(book.Months,total,' in timing,variant.startswith('fused'))
                self.assertEqual('GapSteps++' in emitter,variant=='counters')
                self.assertEqual((dest/'GapR.cs').exists(),variant.endswith('pow'))
                if variant=='vector':
                    self.assertIn('for(;i<length;i++)',timing)
                if variant=='outline':
                    self.assertIn('private void Phase{{id}}(long tick)',emitter)
                if variant.endswith('pow'):
                    self.assertIn('SymbolEqualityComparer.Default.Equals(target.ContainingType,math)',
                                  (dest/'Compiler.cs').read_text())

    def test_saved_build_receipts(self):
        path=Path(__file__).with_name('cs_gap_builds.jsonl')
        rows=[json.loads(line) for line in path.read_text().splitlines()]
        self.assertEqual([r['variant'] for r in rows],list(VARIANTS))
        base=rows[0]
        for r in rows:
            self.assertEqual(r['case'],'myga-base')
            self.assertEqual(r['sites'],7 if r['variant'].endswith('pow') else 0)
            for k in ('Source.cs','Formulas.cs','plan.json','contract.json'):
                self.assertEqual(r['proof'][k],base['proof'][k])
            receipt=r['receipt']
            self.assertEqual(receipt['worker']['image'].lower(),r['proof']['Policy.dll'])
            self.assertEqual(receipt['artifact'],r['proof']['Policy.dll'])
            checked=receipt['checked']
            self.assertEqual(checked,base['receipt']['checked'])
            self.assertEqual(checked['values'],110880)
            self.assertEqual(checked['max_abs_error'],0)
            self.assertEqual(checked['strict_errors'],0)
            self.assertEqual(receipt['worker']['values'].lower(),checked['output_sha256'])

    def test_prepared_host_digest(self):
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            driver=folder/'Trial.dll'
            identity=folder/'host.sha256'
            driver.write_bytes(b'checked')
            line=gap.controls.digest(driver)+'  Trial.dll\n'
            identity.write_text(line)
            self.assertEqual(gap.verify_hashes(identity,folder),{'Trial.dll'})
            identity.write_text(line*2)
            with self.assertRaises(ValueError):
                gap.verify_hashes(identity,folder)
            identity.write_text(line)
            driver.write_bytes(b'unverified')
            with self.assertRaises(ValueError):
                gap.verify_hashes(identity,folder)

    def test_environment_isolation(self):
        with patch.dict(os.environ,{'CS_REDUCTION':'short','PILOT_SPEED':'hist','DOTNET_TieredCompilation':'0'}):
            config=gap.settings('standard',Path('.'))
            with gap.child(config):
                self.assertNotIn('CS_REDUCTION',os.environ)
                self.assertNotIn('PILOT_SPEED',os.environ)
                self.assertEqual(os.environ['DOTNET_TieredCompilation'],'1')
            self.assertEqual(os.environ['DOTNET_TieredCompilation'],'0')

    def test_peer_share_and_control_have_different_denominators(self):
        spec=gap.ROWS[0]
        def run(seconds):
            return dict(runs_s=[seconds]*3,flags=0,outputs=['x']*3,verified_output='x',
                        artifact='a',verified_artifact='a')
        history={(route,spec['case'],'cpu',spec['workers'],i):dict(H=run(4.),F=run(elapsed))
                 for route,elapsed in [('P',2.),('C',3.),('J',1.)] for i in range(6)}
        summary=gap.peers(history,spec,6)
        self.assertAlmostEqual(summary['share'],1/3)
        self.assertAlmostEqual(summary['own_ratio'],4/3)
        self.assertAlmostEqual(summary['residual_us'],2e6/spec['policies'])
        self.assertFalse(summary['near_parity_lower'])
        history.popitem()
        observed=gap.peers(history,spec,6)
        self.assertEqual(observed['status'],'incomplete')
        self.assertEqual(observed['common_blocks'],5)
        self.assertNotIn('lower',observed)
        self.assertNotIn('near_parity_lower',observed)
        self.assertNotIn('share',gap.peers({},spec,6))


if __name__=='__main__':
    unittest.main()
