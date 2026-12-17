import unittest
from copy import deepcopy
import csv_compare as compare


class Diagnostic(unittest.TestCase):
    def setUp(self):
        self.spec = compare.select('C','myga-transfer','cpu',1)
        self.worker = dict(threads=1,n=11200,columns=16,runs_s=[.2,.3,.4],flags=0,image='ABC',output='DEF',
                           handover=[dict(runs=44800,fallbacks=0)])
        self.checked = dict(output_sha256='def')

    def test_select(self):
        self.assertEqual(compare.select('J','base-2','cpu',1)['fields'],20)
        self.assertEqual(compare.select('P','amount2-2','cpu',1)['fields'],22)
        with self.assertRaises(ValueError):
            compare.select('P','myga-transfer','recursive',8)

    def test_csharp(self):
        compare.native_result(self.spec,self.worker,'abc',self.checked)
        for key,bad in [('threads',4),('columns',15),('n',11201),('output','bad'),
                        ('image','bad'),('flags',1),('runs_s',[1.0,2.0]),
                        ('handover',[dict(runs=44800,fallbacks=1)]),
                        ('handover',[dict(runs=44799,fallbacks=0)])]:
            worker = deepcopy(self.worker)
            worker[key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                compare.native_result(self.spec,worker,'abc',self.checked)

    def test_julia(self):
        spec = compare.select('J','myga-base','recursive',1)
        worker = dict(workers=1,policies=11200,columns=16,runs_s=[1,2,3],flags=0,
                      artifact_sha256='abc',output_sha256='def')
        compare.native_result(spec,worker,'abc',self.checked)
        with self.assertRaises(ValueError):
            compare.native_result(spec,worker,'stale',self.checked)


if __name__ == '__main__':
    unittest.main()
