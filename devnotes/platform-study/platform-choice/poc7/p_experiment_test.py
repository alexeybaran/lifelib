"""Small tests of the staged Python-to-C++ optimization experiments."""
import copy
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import p_experiment as experiment


def fixture(delay=0):
    def const(value):
        return dict(op='const', value=value, type='i64' if isinstance(value,int) else 'f64')

    def body(name, expression, **changes):
        return dict(name=name, type=expression['type'], locals=[],
                    stmts=[dict(s='return', x=expression)], **changes)

    power = dict(op='pow', type='f64', a=dict(op='cur',name='x',type='f64'),
                 b=dict(op='cur',name='y',type='f64'))
    prior = dict(op='hist', name='x', type='f64', shift=0,
                 t=dict(op='sub',type='i64',a=dict(op='month',type='i64'),b=const(1)))
    cells = [body('x',const(3.),delay=0,ring_depth=2,ring_size=4),
             body('y',const(2.),delay=0), body('charge',power,delay=0),
             body('prior',prior,delay=delay)]
    return dict(model='fixture', inputs=dict(fields=[], T=4),
                month=dict(cells=cells,max_delay=delay),
                constants=[body('count',const(4))], horizon=dict(type='i64',constant='count'),
                pure_functions=[], keyed_functions=[], quantities=[dict(index=0,cell='charge',delay=0)])


class Experiment(unittest.TestCase):
    def test_domain_signed_zero_reset_and_history(self):
        cpp = experiment.STUDY/'gpu-pilot/backends/cpp'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            emitter = root/'gen.py'
            shutil.copyfile(cpp/'gen.py', emitter)
            experiment.patch_generator(emitter, count=True)
            with patch.dict(os.environ, PILOT_SPEED='cache,hist'):
                Gen = runpy.run_path(str(emitter))['Gen']
            delayed = Gen(fixture(1),'f64')
            delayed.header()
            self.assertEqual(delayed.hist_reads,0)
            model = Gen(fixture(),'f64')
            header = model.header()
            self.assertEqual(model.hist_reads,1)
            (root/'model.h').write_text(header)
            (root/'probe.cpp').write_text(r'''
#include <cassert>
#include "model.h"
int main() {
    Book b{};
    State s{};
    PolInit(&b, 0, &s, 4);
    s.c_x = -0.0;
    s.c_y = 3.0;
    assert(signbit(cb_charge(&b, 0, &s, 0)));
    s.c_x = 0.0;
    assert(!signbit(cb_charge(&b, 0, &s, 0)));
    s.c_x = -2.0;
    s.c_y = 0.5;
    s.err = 8;
    assert(cb_charge(&b, 0, &s, 0) == 0.0 && s.err == (8 | PY_POW));
    s.err = 1;
    assert(cb_charge(&b, 0, &s, 0) == 0.0 && s.err == (1 | PY_POW));
    assert(p7_hits[0] == 1 && p7_misses[0] == 3);
    PolInit(&b, 0, &s, 4);
    assert(s.spmv_0 == 0 && s.err == 0);
    pilot_out_t output[1];
    Month(&b,0,&s,0,output);
    assert(s.err == 16);
    s.err = 0;
    MonthG(&b,0,&s,1,output);
    assert(s.err == 0 && s.c_prior == 3.0 && output[0] == 9.0);
    PolInit(&b, 0, &s, 4);
    assert(s.sph0_x == 0 && s.sph1_x == 0 && s.sph2_x == 0);
}
''')
            subprocess.run(['g++','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off',
                            '-I',cpp,root/'probe.cpp','-ldl','-o',root/'probe'],check=True)
            subprocess.run([root/'probe'],check=True)

    def test_shipped_evidence(self):
        root=Path(__file__).parent
        records=list(map(json.loads,(root/'p_experiment_shipped.jsonl').read_text().splitlines()))
        self.assertEqual([r['variant'] for r in records],['base','counters','combined'])
        control, = [r for r in map(json.loads,(root/'evidence/runs.jsonl').read_text().splitlines())
                    if r['route']=='P' and r['case']=='myga-base' and r['mode']=='cpu']
        for row in records:
            self.assertEqual(row['case'],control['case'])
            self.assertEqual(row['original'],control['artifacts']['myga.json'])
            self.assertEqual(row['checked']['output_sha256'],control['hashes']['values'])
            self.assertEqual(row['checked']['values'],control['values'])
            self.assertEqual(row['checked']['strict_errors'],0)
            self.assertEqual(row['plan'],records[0]['plan'])
            self.assertEqual(row['archive'],experiment.controls.digest(experiment.ARCHIVE))
            self.assertIs(row['qualified'],False)
        sites=records[1]['counters']
        self.assertEqual([s['site'] for s in sites],list(range(8)))
        self.assertEqual(sum(s['hits'] for s in sites),35044)
        self.assertEqual(sum(s['misses'] for s in sites),2175)
        self.assertIn('hist reads scalar 11 of 15',records[1]['generator_log'])

    def test_paired_statistics(self):
        def side(t):
            return dict(runs_s=[t,t+1,t+2],outputs=['same']*3, verified_output='same',
                        artifact=str(t),verified_artifact=str(t), flags=0)
        pairs = [dict(block=i, order=order, A=side(4), B=side(2)) for i,order in enumerate(('AB','BA'))]
        self.assertEqual(experiment.summarize(pairs,2)['median_ratio'],2)
        for key,bad in [('order','AB'), ('block',0)]:
            with self.assertRaises(ValueError):
                experiment.summarize([pairs[0],dict(pairs[1],**{key:bad})],2)
        drift = copy.deepcopy(pairs)
        drift[1]['A']['verified_output'] = 'changed'
        with self.assertRaises(ValueError):
            experiment.summarize(drift,2)
        drift = copy.deepcopy(pairs)
        drift[1]['A'].update(artifact='new',verified_artifact='new')
        with self.assertRaises(ValueError):
            experiment.summarize(drift,2)


if __name__=='__main__':
    unittest.main()
