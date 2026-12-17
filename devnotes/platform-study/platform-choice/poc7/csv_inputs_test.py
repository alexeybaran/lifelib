"""Offline cross-checks. Only these tests read the frozen binary input data."""
import csv
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import modelx as mx
from modelx.core.errors import FormulaError
import numpy as np

import csv_inputs as inputs


class CsvInputs(unittest.TestCase):
    def test_all_shipped_fields(self):
        for product in inputs.FOLDERS:
            task = 'unseen' if product == 'ulsg' else product
            book = inputs.STUDY / 'round2' / (task + '-inputs')
            contract = inputs.schema(product)
            values = inputs.load(task, inputs.PRODUCTS)
            self.assertEqual(contract.keys(), values.keys())
            data = inputs.namespace(values, contract)
            for name, spec in contract.items():
                with self.subTest(product=product, field=name):
                    field = getattr(data, name)
                    exposed = field if spec.get('access') == 'attribute' else field()
                    if spec['kind'] == 'scalar':
                        self.assertIs(type(exposed), int)
                        self.assertEqual(exposed, spec['value'])
                        continue
                    a = values[name]
                    self.assertIs(exposed.a, a)
                    self.assertEqual(a.dtype, np.dtype(spec['dtype']).newbyteorder('<'))
                    self.assertEqual(list(a.shape), spec['shape'])
                    self.assertTrue(a.flags.f_contiguous)
                    self.assertTrue(a.flags.owndata)
                    raw = (book / 'data' / (name + '.bin')).read_bytes()
                    self.assertTrue(a.tobytes(order='F') == raw, name + ' differs from frozen bytes')
                    self.assertIsInstance(exposed[(0,) * a.ndim], (float, int))

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.folder = self.root / inputs.FOLDERS['myga']
        self.folder.mkdir()
        for source in (inputs.PRODUCTS / self.folder.name).glob('*.csv'):
            shutil.copyfile(source, self.folder / source.name)
        self.table = self.folder / 'model_point_table_sec.csv'

    def replace_rows(self, **columns):
        with self.table.open(newline='') as stream:
            rows = list(csv.DictReader(stream))
        for column, values in columns.items():
            for i, value in enumerate(values):
                rows[i][column] = str(value)
        with self.table.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)

    def test_custom_values_and_adjacent_int64(self):
        self.replace_rows(point_id=[2**53, 2**53+1], policy_count=['1.125'])
        with patch.dict(os.environ, POC7_CSV_ROOT=str(self.root)), \
                patch.object(np, 'fromfile', side_effect=AssertionError('unexpected binary input')):
            model = mx.new_model()
            try:
                first = inputs.load('myga')
                self.assertIs(mx.cur_model(), model)
                data = inputs.namespace(first, 'myga')
                self.assertEqual([data.point_id()[i] for i in range(2)], [2**53, 2**53+1])
                self.assertEqual(data.policy_count()[0], 1.125)
                self.replace_rows(policy_count=['2.5'])
                self.assertEqual(inputs.load('myga')['policy_count'][0], 2.5)
                self.assertEqual(data.policy_count()[0], 1.125)
                self.assertIs(mx.cur_model(), model)
            finally:
                model.close()

    def test_missing_csv_never_falls_back(self):
        (self.folder / 'mort_table.csv').unlink()
        with self.assertRaisesRegex((FileNotFoundError, FormulaError), 'mort_table.csv'):
            inputs.load('myga', self.root)

    def test_reject_bad_id_and_restore_session(self):
        model = mx.new_model()
        try:
            for ids in ([7, 7], ['9007199254740993.5'], [2**63]):
                with self.subTest(ids=ids):
                    self.replace_rows(point_id=ids)
                    with self.assertRaisesRegex((ValueError, FormulaError), 'point_id'):
                        inputs.load('myga', self.root)
                    self.assertIs(mx.cur_model(), model)
        finally:
            model.close()


if __name__ == '__main__':
    unittest.main()
