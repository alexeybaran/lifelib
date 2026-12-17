"""Small staging tests. Set POC7_CPP_MYGA to exercise a built CSV loop-run."""
import csv
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import csv_cpp


class CsvCpp(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        env = patch.dict(os.environ, POC7_CSV_ROOT=str(self.root))
        env.start()
        self.addCleanup(env.stop)
        self.products = csv_cpp.HERE.parents[3] / 'lifelib/libraries/uslib/products'
        self.myga = self.root / csv_cpp.PRODUCTS['myga']
        self.myga.mkdir()
        for path in (self.products / self.myga.name).glob('*.csv'):
            shutil.copy(path, self.myga)

    def test_stage(self):
        source = csv_cpp.DATA.parent
        target = self.root / 'cpp'
        (target / 'host').mkdir(parents=True)
        for f in ('gen.py', 'host/pilot.cpp'):
            shutil.copy(source / f, target / f)
        receipt = csv_cpp.stage(self.root, 'myga')
        self.assertEqual(len(receipt['inputs']['sha256']), 7)
        self.assertEqual(receipt, csv_cpp.stage(self.root, 'myga'))
        pilot = (target / 'host/pilot.cpp').read_text().split('static std::string loop_run(')[1].split('\n}')[0]
        self.assertIn('dl::prepare_myga', pilot)
        self.assertNotIn('load_book(', pilot)
        table = target / 'host/csv_data/table.h'
        self.assertNotIn('std::fwrite', table.read_text())
        table.write_text('broken')
        with self.assertRaises(ValueError):
            csv_cpp.stage(self.root, 'myga')

    def test_input_changes(self):
        before = csv_cpp.snapshot('myga')
        path = self.myga / 'mort_table.csv'
        path.write_text(path.read_text() + '\n')
        self.assertNotEqual(before, csv_cpp.snapshot('myga'))
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            csv_cpp.snapshot('myga')

    @unittest.skipUnless(os.getenv('POC7_CPP_MYGA'), 'requires an already built MYGA CSV worker')
    def test_native(self):
        binary = Path(os.environ['POC7_CPP_MYGA']).resolve()

        def run(root=self.root):
            return subprocess.run([binary, 'loop-run', 'shipped', '1', self.root],
                                  env=dict(os.environ, POC7_CSV_ROOT=str(root), PILOT_REPS='1',
                                           PILOT_DATA=str(self.root / 'nonexistent')),
                                  capture_output=True, text=True, cwd=self.root)

        path = self.myga / 'model_point_table_sec.csv'
        with path.open(newline='') as f:
            rows = list(csv.reader(f))

        def update():
            with path.open('w', newline='') as f:
                csv.writer(f).writerows(rows)
            return run()

        result = run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)['input_format'], 'csv')
        amounts = self.root / 'myga_results.bin'
        old = amounts.read_bytes()
        ids = [2**53, 2**53 + 1]
        for row, value in zip(rows[1:], ids):
            row[rows[0].index('point_id')] = str(value)
        rows[1][rows[0].index('policy_count')] = '2.5'
        result = update()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(struct.unpack_from('<qq', (self.root / 'policy.bin').read_bytes()), tuple(ids))
        self.assertNotEqual(old, amounts.read_bytes())
        self.assertNotEqual(run('').returncode, 0)
        for bad in [str(ids[0]), str(2**63), '1.5']:
            rows[2][rows[0].index('point_id')] = bad
            self.assertNotEqual(update().returncode, 0)
        rows.pop(2)
        self.assertNotEqual(update().returncode, 0)


if __name__ == '__main__':
    unittest.main()
