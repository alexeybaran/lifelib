"""Guards around opt-in policy reuse, selector specialization and reporting."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import handover
import p_wide


class Turbo(unittest.TestCase):
    def test_julia_stage(self):
        for flag in ('0','1'):
            for mode in ('cpu','recursive'):
                with tempfile.TemporaryDirectory() as work:
                    folder=Path(work)
                    for name in ('main.jl','NativeCells.jl'):
                        (folder/name).write_bytes((handover.STUDY/'native-performance-recovery/jl'/name).read_bytes())
                    with patch.object(handover,'source',return_value=b'module Cells\nend'), patch.dict(
                            os.environ,POC7_REPORT_MODE=mode,POC7_TURBO=flag,POC7_WIDE='1',
                            POC7_COMPACT='1',POC7_PILOT_SPACE='1'):
                        handover.stage('jl',folder)
                    text=(folder/'main.jl').read_text()
                    self.assertEqual('const POC7_TURBO = true' in text,flag=='1')
                    self.assertEqual('function split_selectors(' in text,mode=='recursive')

    def test_gather_private_state(self):
        decl="""cdef class _c_Projection(_mx_sys.BaseSpace):
    cdef public long long idx
    cdef bint _has_proj_len
    cdef long long _v_proj_len
    cdef short[20][2] _has_x
    cdef double[20][2] _v_x
    cdef _mx_helper_abc.NumericCache _v_overflow
"""
        lines=['def gather(_c_Projection p, double[:, ::1] out):','    n = p.proj_len()',
               '        out[0, t] += p.x(t, K)','        out[1, t] += p.y(t)']
        with tempfile.TemporaryDirectory() as work:
            pxd=Path(work)/'demo_nomx_cy/_mx_classes.pxd'
            pxd.parent.mkdir()
            pxd.write_text(decl)
            body='\n'.join(p_wide.turbo_gather(work,'demo',lines.copy()))
            self.assertIn('memset(&p._has_x[0][0], 0, sizeof(p._has_x))',body)
            self.assertIn('p._v_overflow.reset()',body)
            self.assertIn('0 <= K < 2 and p._has_x[t][K] else p.x(t, K)',body)
            self.assertIn(lines[-1],body)
            self.assertLess(body.index('p._has_proj_len = False'),body.index('p.idx = policy_idx'))
            pxd.write_text(decl+'    cdef int unknown_state\n')
            with self.assertRaises(ValueError):
                p_wide.turbo_gather(work,'demo',lines.copy())

    def test_artifacts(self):
        import wide_proofs as proof
        rows=list(proof.load(Path(__file__).parent/'evidence/turbo.jsonl'))
        self.assertEqual(proof.audit(rows,turbo=True),20)
        for k in ('constants','inlined','invariants','split_cells'):
            row=next(r for r in rows if r.get(k))
            old=row[k]
            row[k]=0
            with self.assertRaises(ValueError):
                proof.audit(rows,turbo=True)
            row[k]=old

    def test_va_reuse(self):
        import json
        import reuse_proofs
        folder=Path(__file__).parent/'evidence'
        rows=list(reuse_proofs.proof.load(folder/'reuse.jsonl'))
        self.assertEqual(reuse_proofs.verify(rows),2)
        probe=[json.loads(line) for line in (folder/'exceptions.jsonl').read_text().splitlines()]
        self.assertEqual([r['total'] for r in probe],[751,751,706,706,14])
        self.assertEqual(len({r['hook'] for r in probe}),1)
        for record in probe:
            self.assertEqual(record['total'],sum(record['counts'].values()))
            self.assertEqual(record['positiveControl'],1)
            self.assertEqual(record['instrumentationErrors'],0)
            self.assertTrue(record['shipped_identical'])
            self.assertEqual(record['handover']['runs'],23)
            self.assertEqual(record['handover']['fallbacks'],0)
        self.assertEqual(probe[2]['policy'],next(r for r in rows if r['route']=='C')['validation']['artifact'])
