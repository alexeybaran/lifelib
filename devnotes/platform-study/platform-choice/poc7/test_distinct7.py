"""Small input and validation checks for the PoC 7 distinct-policy diagnostic."""
import csv
from pathlib import Path
import tempfile
import unittest

import numpy as np

import distinct7 as d


class DistinctBooks(unittest.TestCase):
    def test_book_alignment_and_activation(self):
        with tempfile.TemporaryDirectory() as tmp:
            for case, product in d.CASES.items():
                with self.subTest(case=case):
                    book = Path(tmp)/case
                    d.generate(book, case)
                    summary = d.inspect(book, case)
                    self.assertFalse(summary['qualified'])
                    self.assertGreater(summary['horizons'], 1)
                    self.assertNotEqual(summary['month_load']['4'], summary['cyclic_month_load']['4'])
                    original = d.inputs(product)
                    ids = d.array(book, 'point_id')
                    order = ids - 1
                    schema = d.read(book/'results.json')
                    self.assertNotIn('totals_shipped', schema)
                    self.assertEqual(len(set(ids)), len(ids))
                    for key in d.field_names(product) - {'policy_count','wd_pp'}:
                        np.testing.assert_array_equal(d.array(book,key), d.array(original,key)[order])
                    with (book/'model_point_table_sec.csv').open() as stream:
                        rows = list(csv.DictReader(stream))
                    np.testing.assert_array_equal([int(row['point_id']) for row in rows], ids)
                    np.testing.assert_array_equal([float(row['policy_count']) for row in rows],
                                                  d.array(book,'policy_count'))
                    if product == 'ulsg':
                        np.testing.assert_array_equal(d.array(book,'wd_pp'), (ids == 1)*100)
                    # Only one activating policy per product. No full-book computation here.
                    model = d.raw_model(product, book)
                    index = ids.tolist().index(1)
                    values, decisions, stats = d.project(model, product, schema, index, 1)
                    self.assertGreater(stats['charged_months'], 0)
                    self.assertGreater(stats['hits'], 0)
                    self.assertGreater(stats['misses'], 0)
                    if product == 'ulsg':
                        self.assertEqual(stats['withdrawals'], 79)
                    self.assertEqual(values.shape[0], d.manifest.books[product][4])
                    self.assertEqual(decisions.shape[0], len(d.ref.e.RULES['discrete'][product]))
                    with self.assertRaises(FileExistsError):
                        d.generate(book, case)

    def test_duplicate_ids_and_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = 'myga-transfer'
            book = Path(tmp)/case
            d.generate(book,case)
            for name in ('point_id','policy_count'):
                path = book/'data'/(name+'.bin')
                data = d.array(book,name)
                original = data.copy()
                data[1] = data[0] if name == 'point_id' else np.nan
                data.tofile(path)
                with self.assertRaises(ValueError):
                    d.inspect(book,case)
                original.tofile(path)

    def test_report_and_perturbations(self):
        cols = ['status','net_cf']
        cash = np.array([[1.0,0],[150.0,0]])
        decisions = np.array([[1,0]],dtype='<i8')
        observed = dict(values=cash[None].copy(), discrete=decisions[None].copy(),
                        ids=np.array([5],dtype='<i8'), flags=np.array([0],dtype='<i8'))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for field, a in observed.items():
                a.tofile(path/(field+'.bin'))
            full = d.read_report(path,None,1,cols,['active'],2)
            d.compare(full,0,5,cols,cash,decisions)
            values = d.read_report(None,path/'values.bin',1,cols,['active'],2)
            d.compare(values,0,5,cols,cash,decisions)
            with self.assertRaises(ValueError):
                d.read_report(path,None,2,cols,['active'],2)
        for key, pos, bad in [('ids',0,4), ('flags',0,1), ('discrete',0,0),
                              ('values',0,1+1e-8), ('values',2,np.inf), ('values',3,1e-12)]:
            copy = {k:a.copy() for k,a in observed.items()}
            copy[key].flat[pos] = bad
            with self.subTest(key=key,pos=pos), self.assertRaises(ValueError):
                d.compare(copy,0,5,cols,cash,decisions)


if __name__ == '__main__':
    unittest.main()
