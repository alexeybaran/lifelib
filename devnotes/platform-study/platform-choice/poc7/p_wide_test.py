"""Source-level checks for the optional P portfolio experiments, no builds."""
import ast
import json
import os
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import incumbent
import p_wide


class Wide(unittest.TestCase):
    def test_scope(self):
        for value in ('0','1','true',''):
            with patch.dict(os.environ,POC7_WIDE=value):
                self.assertFalse(p_wide.enabled('H'))
                self.assertEqual(value=='1',p_wide.enabled('F'))

    def test_cpp_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)
            (path/'speed.txt').write_text('PILOT_SPEED=cache,hist\ngen speed M: test\n')
            (path/'model.h').write_text('test')
            flags=dict(toolchain=dict(cxxflags='-ffp-contract=off -fno-fast-math'),pgo='off')
            self.assertIn('header',p_wide.cpp_check(path/'pilot',flags))
            for report in [dict(flags,pgo='on'),dict(flags,toolchain=dict(cxxflags='-ffast-math'))]:
                with self.assertRaises(ValueError):
                    p_wide.cpp_check(path/'pilot',report)
            (path/'speed.txt').write_text('PILOT_SPEED=cache\ngen speed M\n')
            with self.assertRaises(ValueError):
                p_wide.cpp_check(path/'pilot',flags)

    @unittest.skipUnless(os.environ.get('KIT'),'requires pinned toolkit checkout')
    def test_scalar_and_keyed_gather(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)
            incumbent.extract(os.environ['KIT'],incumbent.controls.PINS['KIT_REVISION'],path,'pilot/incumbent/src')
            src=path/'pilot/incumbent/src'
            incumbent.instrument(src)
            p_wide.recursive_stage(src)
            for name in ('myga.py','sec_run.py'):
                ast.parse((src/name).read_text())
            results=path/'results.json'
            results.write_text(json.dumps(dict(quantities=['x','y'],calls={'y':['keyed','K',2]})))
            generate=runpy.run_path(str(src/'gather_gen.py'))['generate']
            source=generate(path,'MODEL',results).read_text()
            self.assertIn('out.shape[0] != 2 or n < 0 or n > out.shape[1]',source)
            self.assertIn('out[0, t] += p.x(t)',source)
            self.assertIn('out[1, t] += p.keyed(t, K, 2)',source)
            self.assertIn('finally:',(src/'myga.py').read_text())
            self.assertIn('acc = outputs(model, i, acc)',(src/'sec_run.py').read_text())
            tree=ast.parse((src/'sec_run.py').read_text())
            node,=[f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name=='compute']
            namespace={}
            exec(compile(ast.Module([node],type_ignores=[]),'sec_run.py','exec'),namespace)
            model=SimpleNamespace(Data=SimpleNamespace(model_point_table=lambda:range(3)))
            def gather(model,i,out=None):
                if out is None:
                    self.assertEqual(i,0)
                    out=[0.,0.,0.]
                for t in range(3-i):
                    out[t]+=i+1
                return out
            for _ in range(2):
                self.assertEqual(namespace['compute'](model,gather,True),([6.,3.,1.],3))
            with self.assertRaises(ValueError):
                p_wide.recursive_stage(src)


if __name__=='__main__':
    unittest.main()
