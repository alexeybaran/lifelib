"""Validate VA profile results without launching either worker."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
P7 = HERE.parent
sys.path.insert(0, str(P7))
from incumbent import controls
from independent_audit import digest, parse, require
import wide_screen

N = 2300
VARIANTS = {'J':'reuse','C':'prefix'}


def shipped(route):
    path = P7/'evidence'/('cross-'+VARIANTS[route])/'pairs.jsonl'
    rows = [r for r in wide_screen.load(path) if r['route'] == route and r['case'] == 'base-2'
            and r['workers'] == 1 and r['mode'] == 'cpu' and 'error' not in r]
    require(rows, 'missing benchmark binding')
    for row in rows:
        wide_screen.verify(row)
        require(row['validation'] == rows[0]['validation'] and row['source'] == rows[0]['source'],
                'mixed archived builds')
    return rows[0]


def gold_digest():
    reference, = [r for r in wide_screen.load(P7/'evidence/references.jsonl') if r['case'] == 'base-2']
    return reference['digests']['values']


def validate_receipt(route, receipt):
    paired = shipped(route)
    proof = paired['validation']
    require(receipt['gold'] == gold_digest() and receipt['route'] == route
            and receipt['qualified'] is False and receipt['policies'] == N and receipt['threads'] == 1
            and receipt['case'] == 'base-2' and receipt['mode'] == 'cpu'
            and receipt['variant'] == VARIANTS[route] and receipt['artifact'] == proof['artifact']
            and receipt['source'] == paired['source'], 'profile identity')
    require(receipt['checked']['values'] == 20*735 and receipt['checked']['strict_errors'] >= 0
            and receipt['recoveries'] == 0, 'shape or recovery')
    if route == 'C':
        require(receipt['engine'] == proof['engine'] and receipt['plan'] == proof['worker']['plan'].lower(),
                'driver or plan drift')
    else:
        require(receipt['profile_source'] == digest(HERE/'profile.jl'), 'Julia profiler differs')
    require(len(receipt['top']) == 8, 'incomplete sample summary')


def top_cs(path):
    rows = []
    for line in path.read_text().splitlines():
        item = re.match(r'^\d+\.\s+(.+?)\s+([0-9.]+)%\s+([0-9.]+)%\s*$', line)
        if item:
            rows.append(dict(method=item[1].split('(')[0], inclusive_pct=float(item[2]),
                             exclusive_pct=float(item[3])))
    return rows[:8]


def top_julia(path):
    text = path.read_text()
    total = int(re.search(r'Total snapshots: (\d+)',text)[1])
    rows = []
    for line in text.splitlines():
        item = re.match(r'^\s*(\d+)\s+(\d+)\s+(\S+)\s+(\d+|\?)\s+(.+)$', line)
        if item and int(item[2]) > 0:
            rows.append(dict(method=item[5].split('(')[0], file=item[3].split('/')[-1],
                             line=item[4], self_samples=int(item[2]), inclusive_samples=int(item[1])))
    return total, sorted(rows, key=lambda r:-r['self_samples'])[:8]


def manifest(path):
    records = [line.split('  ./',1) for line in path.read_text().splitlines()]
    result = {key:value for value,key in records}
    require(len(result) == len(records), 'duplicate staged input')
    # The shell hashes its own in-progress manifest on some runs.
    result.pop('inputs.sha256', None)
    return result


def julia(work, output, proof, checked):
    a = output/'artifacts'
    e = output/'evidence'
    src = work/'tree/native-performance-recovery/jl'
    model = work/'tree/native-study/julia/models/va.jl'
    parts = [p.read_bytes() for p in (model, a/'revision.jl', a/'report.jl', src/'NativeCells.jl',
                                        src/'main.jl')]
    parts.append((src/'loop.jl').read_bytes()+(src/'clock.jl').read_bytes())
    identity = hashlib.sha256(b'\0'.join(parts)).hexdigest()
    stats = dict(line.split('\t',1) for line in (e/'summary.tsv').read_text().splitlines())
    require(identity == (a/'artifact.sha256').read_text().strip() == stats['identity'] == proof['artifact'],
            'Julia executable source drift')
    require(stats['mode'] == 'cpu' and int(stats['threads']) == 1 and int(stats['policies']) == N,
            'Julia workload mismatch')
    original = work/'runs'/Path(proof['stamp']['command'][-2]).parent.name/'artifacts'
    actual = manifest(a/'inputs.sha256')
    validation = manifest(original/'inputs.sha256')
    require(actual.pop('profile.jl') == digest(HERE/'profile.jl')
            and validation.pop('models/override.jl') == digest(a/'revision.jl')
            and actual == validation, 'staged Julia inputs differ')
    require(re.findall(r'^recoveries=(\d+)$',(output/'output.log').read_text(),re.M) == ['0'],
            'Julia recovery or incomplete run')
    total, rows = top_julia(e/'profile.txt')
    return dict(artifact=identity, source=digest(a/'revision.jl'), recoveries=0,
                profile_source=digest(HERE/'profile.jl'), profile_sha256=digest(e/'profile.txt'),
                report_sha256=digest(a/'report.jl'), input_manifest=digest(a/'inputs.sha256'),
                version=stats['version'], snapshots=total, top=rows, checked=checked,
                state_bytes=int(stats['state_bytes']), warm_allocations_bytes=int(stats['warm_allocations_bytes']))


def csharp(root, output, proof, checked):
    engine = root/'portfolio/cs-engine/cs/driver/bin/Trial.dll'
    a = output/'artifacts/cpu/base-benchmark'
    worker, = [parse(line) for line in (output/'run.log').read_text().splitlines()
               if line.startswith('{') and '"image"' in line]
    identity = parse((a/'identity.json').read_bytes())
    for key, name in [('image','Policy.dll'), ('source','Source.cs'), ('generated','Generated.cs'),
                      ('formulas','Formulas.cs'), ('plan','plan.json')]:
        require(identity[key].lower() == digest(a/name) == proof['worker'][key].lower(),
                ('C# worker drift', key))
    require(worker['label'] == 'base-2' and worker['mode'] == 'cpu' and worker['threads'] == 1
            and worker['n'] == N and worker['columns'] == 20 and worker['flags'] == 0,
            'C# workload mismatch')
    require(digest(engine) == proof['engine'] and worker['image'].lower() == proof['artifact']
            and worker['plan'] == identity['plan'] and worker['mvid'] == proof['worker']['mvid']
            and worker['output'].lower() == checked['output_sha256'], 'C# timed identity')
    counter, = worker['handover']
    require(counter['runs'] == 4*N and counter['fallbacks'] == 0, 'C# fallback')
    return dict(artifact=digest(a/'Policy.dll'), source=digest(a/'Source.cs'), engine=digest(engine),
                plan=digest(a/'plan.json'), runs=counter['runs'], recoveries=counter['fallbacks'],
                profile_sha256=digest(output/'top.txt'), trace_sha256=digest(output/'trace.nettrace'),
                top=top_cs(output/'top.txt'), checked=checked)


def verify(run, route, output):
    root = run/(VARIANTS[route]+'-handover')
    work = root/'portfolio/base-2'/route/'cpu'
    proof = parse((work/'validated.json').read_bytes())
    archived = shipped(route)['validation']
    require(proof['artifact'] == archived['artifact'] and proof['checked'] == archived['checked']
            and proof['stamp']['exit'] == 0, 'profiled build differs from archived worker')
    with np.load(run/'gold/base-2.npz') as data:
        gold = data['values']
    require(gold.shape == (23,22,735) and hashlib.sha256(gold.tobytes()).hexdigest()
            == gold_digest(), 'VA gold drift')
    path = output/('evidence/totals.bin' if route == 'J' else 'totals.bin')
    checked = controls.verify_values(path, gold[:,:20], N)
    record = (julia(work, output, proof, checked) if route == 'J' else
              csharp(root, output, proof, checked))
    record.update(case='base-2', mode='cpu', route=route, variant=VARIANTS[route],
                  qualified=False, policies=N, threads=1, gold=gold_digest())
    validate_receipt(route, record)
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, help='parent scratch directory containing both profiled builds')
    parser.add_argument('--julia', type=Path, help='Julia profile directory')
    parser.add_argument('--csharp', type=Path, help='dotnet-trace output directory')
    args = parser.parse_args()
    if args.run:
        if not (args.julia or args.csharp):
            parser.error('specify --julia and/or --csharp')
        for key, folder in [('J',args.julia),('C',args.csharp)]:
            if folder:
                print(json.dumps(verify(args.run,key,folder),sort_keys=True))
    else:
        if args.julia or args.csharp:
            parser.error('specify --run for raw profile verification')
        archived = list(wide_screen.load(HERE/'profiles.jsonl'))
        require([r['route'] for r in archived] == ['J','C'], 'profile inventory')
        for r in archived:
            validate_receipt(r['route'],r)
        print('Two archived profile identities matched. Raw totals require --run.')
