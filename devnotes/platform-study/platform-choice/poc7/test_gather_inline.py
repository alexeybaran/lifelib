"""Small source and behavior checks for the optional compiled P gather."""
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import gather_inline


PY = '''class _c_Projection(_mx_sys.BaseSpace):
    @_mx_cy.ccall
    def cash(self, t: _mx_cy.longlong) -> _mx_cy.double:
        if _mx_cy.cast(_mx_cy.ulonglong, t) < 3:
            if self._has_cash[t]:
                return self._v_cash[t]
            else:
                val = self._f_cash(t)
                self._v_cash[t] = val
                self._has_cash[t] = True
                return val
        else:
            raise _mx_sys._mx_out_of_range("Projection.cash", "t in [0, 3)", ("t",), (t,))
'''
PXD = '''cdef class _c_Projection(_mx_sys.BaseSpace):
    cdef short[3] _has_cash
    cdef double[3] _v_cash
    cdef double _f_cash(_c_Projection self, long long t)
    cpdef double cash(_c_Projection self, long long t)
'''
PUBLIC = ['    for t in range(n):',
          '        out[0, t] += p.cash(t)',
          '        out[1, t] += p.keyed(t, 2)',
          '    return n']
GUARD = '    if type(p) is not _c_Projection or p._mx_spaces or p._mx_itemspaces or p._mx_cells:'


class GatherInline(unittest.TestCase):
    def generate(self, source=PY, declarations=PXD, guard=GUARD):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'Model_nomx_cy'
            path.mkdir()
            (path / '_mx_classes.py').write_text(source)
            (path / '_mx_classes.pxd').write_text(declarations)
            lines = [guard, '        raise ValueError()', *PUBLIC]
            lines[3] = '        out[0, t] += p._v_cash[t] if p._has_cash[t] else p.cash(t)'
            count = gather_inline.inline_gather(temp, 'Model', lines, PUBLIC)
            return count, lines[2:]

    def test_requires_exact_receiver_and_public_abi(self):
        with self.assertRaises(ValueError):
            self.generate(guard='    if False:')
        for changed in [PY.replace('return val', 'return val + 1'),
                        PY.replace('self._has_cash[t] = True', 'self._has_cash[t] = False'),
                        PY.replace('if self._has_cash[t]:', 'if self.guard(t) and self._has_cash[t]:'),
                        PY.replace('0, 3', '0, 4'), PY.replace('ccall', 'cfunc'), PY + PY]:
            self.assertEqual(self.generate(source=changed), (0, PUBLIC))
        for changed in [PXD.replace('short[3]', 'short[4]'), PXD.replace('double[3]', 'bint[3]'),
                        PXD.replace('long long t', 'int t'), PXD.replace('cdef double _f_cash', 'cpdef double _f_cash')]:
            self.assertEqual(self.generate(declarations=changed), (0, PUBLIC))

    def test_hits_misses_failure_and_range(self):
        count, lines = self.generate()
        self.assertEqual(count, 1)
        self.assertEqual(lines[0], '    if n <= 3:')
        # The emitted loop is valid Python as well as Cython. Exercise both
        # branches against identical objects with a pre-existing hit.
        def observe(body, n, failure):
            trace = []
            values, ready = [9., -1., -1.], [True, False, False]
            out = {(i, t): 10. for i in range(2) for t in range(n)}

            def formula(t):
                trace.append(('formula', t))
                if t == failure:
                    raise RuntimeError('cycle')
                return 0. if t == 1 else -2.

            def cash(t):
                if t >= 3:
                    raise IndexError(t)
                if not ready[t]:
                    values[t] = formula(t)
                    ready[t] = True
                return values[t]

            def keyed(t, k):
                trace.append(('keyed', t, k))
                return cash(t) + k

            p = SimpleNamespace(_v_cash=values, _has_cash=ready, _f_cash=formula,
                                cash=cash, keyed=keyed)
            scope = {}
            exec('def run(p, out, n):\n' + '\n'.join(body), scope)
            try:
                result = scope['run'](p, out, n)
            except (RuntimeError, IndexError) as exc:
                result = type(exc), exc.args
            return result, trace, out, values, ready

        for n, failure in [(0, None), (3, None), (3, 1), (4, None)]:
            self.assertEqual(observe(lines, n, failure), observe(PUBLIC, n, failure))

    def test_opt_in_and_standalone_stage(self):
        with patch.dict(os.environ, POC7_INLINE_GATHER='0'):
            self.assertEqual(gather_inline.stage(None, None), '')
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, POC7_INLINE_GATHER='1'):
            generator = Path(temp) / 'gather_gen.py'
            generator.write_text('def generate(build, name, results):\n    turbo_gather(build, name, lines)\n')

            def change(path, old, new):
                text = path.read_text()
                self.assertEqual(text.count(old), 1)
                path.write_text(text.replace(old, new))
                return new

            gather_inline.stage(Path(temp), change)
            scope = {}
            exec(generator.read_text(), scope)
            self.assertIn('inline_gather', scope)
            self.assertIn('public = lines.copy()', generator.read_text())


if __name__ == '__main__':
    unittest.main()
