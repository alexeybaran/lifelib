"""Reversible CPU experiments on the editable P schedule. Never a qualification run."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

import campaign
import loops
import manifest
import performance
from incumbent import STUDY, change, controls

ARCHIVE = STUDY / 'gpu-pilot/backends/results-laptop/followup/item1-cpp-caching/scripts/cpp_patch.py'
CASES = [case for base, edit, *_ in manifest.books.values() for case in (base, edit)]
OPTIONS = {
    'base': (),
    'memo': ('cache',),
    'short': ('hist',),
    'both': ('cache', 'hist'),
    'checked': ('checked',),
    'contiguous': ('transpose',),
    'checked-contiguous': ('checked', 'transpose'),
    'inline-auto': ('inline-auto',),
    'no-lto': ('no-lto',),
    'combined': ('cache', 'hist', 'transpose'),
    'counters': ('cache', 'hist', 'count'),
}
DEFAULT = ('memo', 'short', 'both')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def patch_generator(gen, count=False):
    """Reuse the archived C++ transfer, excluding speculative evaluation and inferred keys."""
    original = gen.read_text()
    require('PILOT_SPEED' not in original and 'spmv_' not in original, 'inspect new emitter first')
    # The archived script checks each text anchor using asserts. Force assertions on.
    env = os.environ.copy()
    env.pop('PYTHONOPTIMIZE', None)
    subprocess.run([sys.executable, ARCHIVE, gen, gen], env=env, check=True)
    source = gen.read_text()
    start = source.index('    # ---- generation-time classes')
    end = source.index('    def memo_site(', start)
    # Site classification by inferred invariance could hoist a failing operation
    # across a lazy guard. Retain the single-entry bitwise path at every live use.
    source = source[:start] + source[end:]
    gen.write_text(source)
    change(gen, '        self.cur_locals = self.top_lets(fn)\n', '')
    change(gen, '                cs = self.cached_site(n)\n                if cs: return cs\n', '')
    change(gen, '            cs = self.cached_site(n)\n            if cs: return cs\n', '')
    # The archived rotation reads an uninitialized previous value on the first
    # month. Reset all history scalars and valid bits before any policy code.
    change(gen, """        for i in range(len(self.memos)):
            L.append(f'    s->spmv_{i} = 0;')
""", '')
    anchor = "        L.append('    s->err = 0; s->err_cell = 0; s->T0 = 0;')"
    change(gen, anchor, anchor + """
        for i in range(len(self.memos)):
            L.append(f'    s->spmv_{i} = 0;')
        if self.sp_hist:
            for nm, (depth, _) in self.rings.items():
                if depth <= 2:
                    for age in range(depth + 1):
                        L.append(f'    s->sph{age}_{nm} = 0;')
""")
    anchor = "        c = call(*[f'a{q}_{i}' for q in range(len(args))])"
    change(gen, anchor, anchor + '''
        SPEED_LOG.append('site %d %s %s' % (i, self.p7_owner, c.partition('(')[0]))''')
    anchor = "        self.in_const = kind == 'const'"
    change(gen, anchor, anchor + "\n        self.p7_owner = kind + '.' + fn['name']")
    if count:
        change(gen, '        # the State\n', """        L.append(f'static thread_local unsigned long long p7_hits[{max(1,len(self.memos))}], p7_misses[{max(1,len(self.memos))}];')
        L.append(f'#define P7_SITES {len(self.memos)}')
        # the State
""")
        change(gen, 's->err |= s->spme_{i};', '++p7_hits[{i}]; s->err |= s->spme_{i};')
        change(gen, 'i64 e_{i} = s->err;', '++p7_misses[{i}]; i64 e_{i} = s->err;')
    require('self.cached_site(' not in gen.read_text(), 'unexpected cache path')


def transpose(host):
    """Interleave output fields in each worker. Invert once during the timed reduction."""
    change(host, 'tot[q * T + tq] += o[q];', 'tot[tq * PILOT_NQ + q] += o[q];')
    change(host, '''        for (size_t k = 0; k < totals.size(); ++k) totals[k] = wb[0].tot[k];
        for (int w = 1; w < W; ++w)                                   // worker totals added in worker order
            for (size_t k = 0; k < totals.size(); ++k) totals[k] += wb[w].tot[k];''',
           '''        for (i64 t = 0; t < T; ++t) {
            for (int q = 0; q < PILOT_NQ; ++q) {
                const i64 k = t * PILOT_NQ + q;
                double total = wb[0].tot[k];
                for (int w = 1; w < W; ++w) total += wb[w].tot[k];
                totals[q * T + t] = total;
            }
        }''')


def edit(cpp, variant):
    features = OPTIONS[variant]
    gen, host, run = cpp/'gen.py', cpp/'host/pilot.cpp', cpp/'run.sh'
    files = (gen, host, run)
    before = {p: p.read_text() for p in files}
    if 'cache' in features or 'hist' in features:
        patch_generator(gen, 'count' in features)
    if 'count' in features:
        # This insertion goes before loops.prepare adds its pass checks.
        anchor = '    const double warm = once();'
        change(host, anchor, anchor + """
    for (int i = 0; i < P7_SITES; ++i)
        std::cerr << "P7_SITE " << i << " " << p7_hits[i] << " " << p7_misses[i] << std::endl;
""")
    if 'transpose' in features:
        transpose(host)
    if 'no-lto' in features:
        change(run, '-flto=auto', '-fno-lto')
    # Reject an undersized OpenMP team instead of recording the request as observed.
    anchor = '        const int w = omp_get_thread_num();\n        wb[w].alloc((size_t)PILOT_NQ * T);'
    change(host, anchor, '        if (omp_get_num_threads() != W) std::abort();\n' + anchor)
    return ''.join(''.join(difflib.unified_diff(before[p].splitlines(True), p.read_text().splitlines(True),
                     'a/'+str(p.relative_to(cpp)), 'b/'+str(p.relative_to(cpp)))) for p in files)


def settings(variant):
    # loops.prepare supplies -ffp-contract=off and both sides retain bounds checks.
    for key in list(os.environ):
        if key.startswith('PILOT_'):
            del os.environ[key]
    flags = OPTIONS[variant]
    os.environ['PILOT_SPEED'] = ','.join(k for k in flags if k in ('cache', 'hist'))
    if 'checked' in flags:
        os.environ['PILOT_NO_MONTHG'] = '1'
    if 'inline-auto' in flags:
        os.environ['PILOT_CPU_NOFORCEINLINE'] = '1'


def stage(root, directory, case, variant):
    """Rebuild the candidate from its verified plan. No historical control inputs."""
    model = manifest.product(case)
    screen = root/'screen/P'/case/'cpu'
    target = directory/'screen/P'/case/'cpu'
    dest = target/'tmp-p7'
    dest.mkdir(parents=True)
    (directory/'gold').symlink_to(root/'gold')
    plan = model+'.json'
    (target/'artifacts').mkdir()
    shutil.copyfile(screen/'artifacts'/plan, target/'artifacts'/plan)
    original, = screen.glob('tmp*/cpp')
    (dest/'schedule').mkdir()
    shutil.copyfile(original.parent/'schedule'/plan, dest/'schedule'/plan)
    cpp = dest/'cpp'
    cpp.mkdir()
    for name in ('gen.py', 'run.sh', 'pyrt.h', 'kernel_driver.cuh'):
        shutil.copyfile(original/name, cpp/name)
    shutil.copytree(original/'host', cpp/'host')
    patch = edit(cpp, variant)
    (directory/'experiment.patch').write_text(patch)
    settings(variant)
    report = loops.run(directory, case, 'F', 1)
    performance.passes(report)
    work = directory/'portfolio'/case/'cpp/F'
    binary = work/'cpp/build'/model/'f64/bin'
    header = (binary/'model.h').read_text()
    flags = OPTIONS[variant]
    speed = (binary/'speed.txt').read_text() if (binary/'speed.txt').exists() else ''
    require(('spmv_' in header) == ('cache' in flags), 'memo emission mismatch')
    require(('sph0_' in header) == ('hist' in flags), 'history emission mismatch')
    if 'hist' in flags:
        require(re.search(r'hist reads scalar [1-9]\d* of', speed), 'no short history reads')
    build = report['build']
    cflags = build['toolchain']['cxxflags'].split()
    require('-ffp-contract=off' in cflags and '-fno-fast-math' in cflags and
            ('-fno-lto' in cflags) == ('no-lto' in flags) and build['pgo']=='off', 'compiler drift')
    for key, option in [('PILOT_NO_MONTHG','checked'), ('PILOT_CPU_NOFORCEINLINE','inline-auto')]:
        require((key in build['switches']) == (option in flags), 'switch drift')
    counters = []
    sites = {int(i):(owner, operation) for i,owner,operation in
             re.findall(r'^site (\d+) (\S+) (\S+)$', speed, flags=re.MULTILINE)}
    if 'count' in flags:
        log, = (work/'runs').glob('*/stderr.log')
        for line in log.read_text().splitlines():
            if line.startswith('P7_SITE '):
                site, hits, misses = map(int, line.split()[1:])
                require(site==len(counters), 'site order')
                owner, operation = sites[site]
                counters.append(dict(site=site, owner=owner, operation=operation,
                                     hits=hits, misses=misses))
        require(len(counters)==int(re.search(r'#define P7_SITES (\d+)', header)[1])>0, 'missing profile')
    receipt = dict(variant=variant, checked=report, counters=counters, generator_log=speed,
                   monthg=('#if !defined(PILOT_GPU)\n#define PILOT_HAS_MONTHG 1' in header and
                           'checked' not in flags),
                   pilot_bytes=(binary/'pilot').stat().st_size, header=controls.digest(binary/'model.h'),
                   generator=controls.digest(cpp/'gen.py'), original_generator=controls.digest(original/'gen.py'),
                   patch=controls.digest(directory/'experiment.patch'), archive=controls.digest(ARCHIVE),
                   build_invocation=json.loads((work/'build/invocation.jsonl').read_text()))
    return receipt


def summarize(rows, blocks):
    require(len(rows) == blocks and blocks >= 2 and blocks % 2 == 0, 'unbalanced blocks')
    for index, row in enumerate(rows):
        require(row['block']==index and row['order']==('AB' if index%2==0 else 'BA'), 'pair order')
        require(row['A']['verified_output']==row['B']['verified_output'], 'changed aggregate bits')
    results = {}
    for side in 'AB':
        require(len({r[side]['artifact'] for r in rows})==1, 'changed binary')
        results[side] = [min(performance.passes(r[side])) for r in rows]
    ratios = [a/b for a,b in zip(results['A'],results['B'],strict=True)]
    return dict(blocks=blocks, baseline_s=statistics.median(results['A']),
                variant_s=statistics.median(results['B']), ratios=ratios,
                median_ratio=statistics.median(ratios),
                development_interval=performance.interval(ratios), qualified=False)


def run(root, out, cases, variants, workers, blocks):
    host = campaign.capacity()
    require(max(workers)<=host['available'], 'worker count exceeds quota')
    require(blocks>=0 and blocks%2==0, 'choose zero or an even number of blocks')
    builds = {}
    specs = [s for s in manifest.timing if s['route']=='P' and s['mode']=='cpu' and
             s['case'] in cases and s['workers'] in workers]
    require(len(specs)==len(cases)*len(workers), 'unregistered workload')
    for case in cases:
        campaign.gate(root, next(s for s in specs if s['case']==case))
        for variant in ['base', *variants]:
            record = dict(case=case, variant=variant, host=host, started=time.time())
            try:
                build = stage(root, out/case/variant, case, variant)
                record.update(build)
                if variant!='base':
                    baseline = builds[case,'base']
                    for key in ('plan', 'original', 'verified_output'):
                        require(baseline[key]==build['checked'][key], 'shipped mismatch '+key)
                builds[case,variant] = build['checked']
                record['ok'] = True
            except Exception as exc:
                record.update(ok=False, error=str(exc))
                raise
            finally:
                controls.append(out/'builds.jsonl', record)
            print('verified', case, variant, flush=True)
    jobs = [(s,v) for s in specs for v in variants if v!='counters']
    rng = random.Random(performance.RULES['seed'])
    history = {}
    for block in range(blocks):
        rng.shuffle(jobs)
        for spec,variant in jobs:
            case = spec['case']
            order = 'AB' if block%2==0 else 'BA'
            row = dict(spec, variant=variant, block=block, order=order, qualified=False, host=host)
            row['control'] = 'editable P baseline'
            try:
                for side in order:
                    build = 'base' if side=='A' else variant
                    settings(build)
                    result = loops.run(out/case/build,case,'F',spec['workers'],spec['policies'])
                    row[side] = result
                    performance.passes(result)
                    require(result['artifact']==builds[case,build]['artifact'], 'binary changed since validation')
                require(row['A']['verified_output']==row['B']['verified_output'], 'changed aggregate bits')
                row['ok'] = True
            except Exception as exc:
                row.update(ok=False,error=str(exc))
                raise
            finally:
                controls.append(out/'pairs.jsonl',row)
            history.setdefault((case,variant,spec['workers']),[]).append(row)
    for (case,variant,w),rows in history.items():
        stats = summarize(rows,blocks)
        controls.append(out/'summary.jsonl',dict(case=case,variant=variant,workers=w,**stats))


def export_checks(source, dest):
    """Export shipped build records without local paths or development timings."""
    with source.open() as stream, dest.open('w') as output:
        for record in map(json.loads, stream):
            require(record['ok'], 'failed build')
            report=record['checked']
            performance.passes(report)
            require(not report['checked']['strict_errors'], 'bad shipped report')
            row={k:record[k] for k in ('case','variant','archive','original_generator','generator',
                                       'header','patch','pilot_bytes','generator_log','counters','monthg')}
            row.update({k:report[k] for k in ('original','plan','artifact','checked')})
            row.update(toolchain=report['build']['toolchain'],qualified=False)
            print(json.dumps(row,sort_keys=True,allow_nan=False),file=output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case',choices=CASES,action='append')
    parser.add_argument('--variant',choices=sorted(set(OPTIONS)-{'base'}),action='append')
    parser.add_argument('--workers',choices=[1,4,8],type=int,action='append')
    parser.add_argument('--blocks',type=int,default=performance.RULES['screen'],
                        help='zero for shipped correctness and profiles only')
    args=parser.parse_args()
    root=Path(os.environ['RUN']).resolve(strict=True)
    with Path('/tmp/lifelib-poc7-benchmark.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        out=Path(tempfile.mkdtemp(prefix='p-experiment-',dir=root))
        print(out,flush=True)
        run(root,out,list(dict.fromkeys(args.case or CASES)),
            list(dict.fromkeys(args.variant or DEFAULT)),
            list(dict.fromkeys(args.workers or [1,4])),args.blocks)


if __name__=='__main__':
    main()
