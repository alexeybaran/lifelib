#!/usr/bin/env python3
"""Independently verify the fast original-worker VA edit bridges."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

import regressions
from verify import POC5, TRIAL, digest, emit, failure_details


CASES = ('base-2', 'amount2-2', 'new1-2')
ALTERNATES = dict(zip(CASES[1:], regressions.FAST_ALTERNATES))


def worker_command(language, artifact, book, dest):
    arguments = (dest, book) if language == 'cs' else (book, dest)
    return ['bash', str(POC5 / 'fast' / language / 'replay.sh'), 'run', artifact, 'shipped', '1', *arguments]


def build_truth(out, p4):
    books, gold = out / 'books', out / 'gold'
    book = books / 'fast-data'
    if not book.is_dir():
        regressions.build_fast(books, p4.VA, p4.require)
    for key in regressions.FAST_ALTERNATES:
        path = gold / (key + '.json')
        if path.is_file() and (gold / (key + '.npz')).is_file():
            row = p4.e.read(path)
            p4.require(row['inputs'] == p4.fingerprint(book), 'fast-bridge alternate book changed')
        else:
            row = regressions.generate(key, books, gold, p4)
        emit(row)


def run(command, work, name, timeout, out):
    env = dict(os.environ, TMPDIR=str(work))
    for key in tuple(env):
        if key.startswith(('POC4_', 'POC5_', 'PILOT_')):
            del env[key]
    env['POC5_LOOP_BACKEND'] = str(out / 'controls/loop-source/devnotes/platform-study/gpu-pilot/backends')
    env['POC5_MATCHED_SCHEDULE'] = str(out / 'controls/matched/schedule/va.json')
    stdout = work / (name + '.stdout.log')
    stderr = work / (name + '.stderr.log')
    start = time.perf_counter()
    with stdout.open('w') as stream, stderr.open('w') as errors:
        with subprocess.Popen(command, env=env, stdout=stream, stderr=errors, start_new_session=True) as result:
            try:
                exit_code = result.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                os.killpg(result.pid, signal.SIGKILL)
                result.wait()
                raise
    return dict(command=list(map(str, command)), exit=exit_code, wall_s=time.perf_counter()-start,
                stdout=str(stdout), stderr=str(stderr))


def artifact_identity(root, language, require):
    receipt = root / ('identity.sha256' if language == 'cs' else 'manifest.json')
    require(root.is_dir() and receipt.is_file(), 'missing build receipt', str(receipt))
    files = sorted(path for path in root.rglob('*') if path.is_file())
    require(bool(files), 'empty native artifact')
    if language == 'cs':
        verified = subprocess.run(['sha256sum', '--check', '--status', str(receipt)], cwd=root)
        require(verified.returncode == 0, 'C# bridge manifest file digest mismatch')
        require((root / 'bridge.json').is_file(), 'missing C# bridge plan receipt')
    else:
        manifest = json.loads(receipt.read_text())
        require(isinstance(manifest, dict) and manifest, 'empty Julia bridge manifest')
    return {path.relative_to(root).as_posix(): digest(path) for path in files}


def edit_proof(root, language, key, require):
    expected = {'amount2-2': 2, 'new1-2': 5}.get(key)
    if language == 'cs':
        proof = json.loads((root / 'bridge.json').read_text())
        if expected is None:
            require(proof.get('edit') == 'none', 'base bridge changed expense formula')
        else:
            require(proof['lag'] == expected and proof['first'] >= expected and proof['ring'] > expected and
                    proof['producerDelay'] == proof['consumerDelay'], 'C# edit has unproved premium lifetime')
        return proof
    plan = json.loads((root / 'layout-plan.json').read_text())
    proof = plan['source_derived_edit']
    if expected is None:
        require(proof is None, 'base bridge changed expense formula')
    else:
        require(proof['lag'] == expected and proof['size'] > proof['distance'] >= expected and
                proof['source_delay'] == proof['dest_delay'] and
                proof['producer_order'] < proof['consumer_order'], 'Julia edit has unproved premium lifetime')
    return proof


def worker_receipt(stamp, require, index=-1):
    raw = Path(stamp['stdout']).read_text()
    decoder = json.JSONDecoder()
    reports = []
    cursor = 0
    for line in raw.splitlines(keepends=True):
        if line.startswith('{'):
            data, _ = decoder.raw_decode(raw, cursor)
            reports.append(data)
        cursor += len(line)
    require(bool(reports), 'missing runtime receipt')
    result = reports[index]
    require(result.get('ok', True), 'worker runtime status', result)
    if 'errors' in result:
        require(not result['errors']['flags'] and not result['errors']['policies'], 'worker error counters', result)
    return result


def check_runtime_receipt(language, worker, root, report, book, row, require):
    if language == 'jl':
        require((worker['book'], worker['count'], worker['workers'], worker['columns'], worker['flags']) ==
                ('shipped', row['ids'], 1, 22, 0), 'Julia worker shape or status differs', worker)
        names = {'generated_sha256': 'model_f64.jl', 'plan_sha256': 'layout-plan.json',
                 'manifest_sha256': 'manifest.json'}
    else:
        require((worker['policies'], worker['workers'], worker['columns'], worker['precision']) ==
                (row['ids'], 1, 22, 'f64'), 'C# worker shape differs', worker)
        names = {'generated_sha256': 'worker/Model.g.cs', 'plan_sha256': 'plan.json',
                 'manifest_sha256': 'identity.sha256',
                 'executable_sha256': 'worker/bin/Release/net10.0/Backend.dll'}
        manifest = Path(worker['out']).parent / 'input.sha256'
        require(worker['input_sha256'] == digest(manifest), 'C# runtime raw-book digest differs')
        verified = subprocess.run(['sha256sum', '--check', '--status', str(manifest)], cwd=book)
        require(verified.returncode == 0, 'C# runtime read different raw inputs')
    for field, file in names.items():
        require(worker[field].lower() == digest(root / file), 'running fast bridge artifact differs', file)
    output_hashes = {path.name: digest(path) for path in report.iterdir()}
    if language == 'cs':
        require(worker['output_sha256'] == output_hashes['values.bin'], 'C# reported FP64 digest differs')
    reported = worker['hashes'] if language == 'cs' else worker['output_sha256']
    require(reported == output_hashes, 'running fast bridge output differs')


def cases(out, check, p4, language, key, timeout):
    work = out / 'fast-independent' / language / key / str(time.time_ns())
    work.mkdir(parents=True)
    artifact = work / 'artifact'
    launcher = ['bash', str(POC5 / 'fast' / language / 'replay.sh')]
    command = [*launcher, 'build']
    if language == 'cs':
        command.extend((artifact, key.removesuffix('-2'), '22'))
    else:
        command.extend((key, artifact, '22'))
    group = dict(language=language, revision=key, classification='prepared-kernel edit bridge',
                 work=str(work), output_columns=22)
    try:
        build = run(command, work, 'build', timeout, out)
        p4.require(build['exit'] == 0, 'bridge build failed', build)
        identity = artifact_identity(artifact, language, p4.require)
        proof = edit_proof(artifact, language, key, p4.require)
    except Exception as error:
        row = dict(group, status='failed-build', reason=str(error))
        emit(row)
        (work / 'build-result.json').write_text(json.dumps(row, sort_keys=True))
        return False
    gold = out / 'gold'
    evaluations = [(key, p4.VA)]
    if key in ALTERNATES:
        evaluations.append((ALTERNATES[key], out / 'books/fast-data'))
    passed = True
    paired = language == 'jl' and len(evaluations) == 2
    paired_stamp = None
    for index, (label, book) in enumerate(evaluations):
        metadata = p4.e.read(gold / (label + '.json'))
        dest = work / label
        row = dict(group, key=label, build=build, artifacts=identity, input=p4.fingerprint(book), edit_proof=proof)
        try:
            p4.require(passed, 'shipped report must pass before alternate book', label)
            p4.require(row['input'] == metadata['inputs'], 'stale raw book at execution', label)
            if paired and paired_stamp is None:
                arguments = [entry for case, raw in evaluations for entry in (raw, work / case)]
                paired_stamp = run([*launcher, 'run-pair', artifact, '1', *arguments], work, 'paired', timeout, out)
            stamp = paired_stamp if paired else run(worker_command(language, artifact, book, dest), work, label, timeout, out)
            row['execution'] = stamp
            p4.require(stamp['exit'] == 0, 'bridge worker failed', stamp)
            row['worker_index'] = index if paired else -1
            row['worker'] = worker_receipt(stamp, p4.require, row['worker_index'])
            identity_after = artifact_identity(artifact, language, p4.require)
            p4.require(identity_after == identity, 'bridge artifact changed during projection', label)
            row.update(check.validate(dest, label, gold=gold))
            check_runtime_receipt(language, row['worker'], artifact, dest, book, row, p4.require)
            row['same_built_artifact'] = True
            row['same_loaded_module'] = paired
            if label != key:
                p4.require(row['input'] != p4.fingerprint(p4.VA), 'alternate data are identical to shipped')
                row['witness'] = metadata['witness']
        except Exception as error:
            row.update(failure_details(error, metadata))
            passed = False
        emit(row)
        (work / (label + '.json')).write_text(json.dumps(row, sort_keys=True))
    return passed


def audit_case(out, check, p4, language, key):
    attempts = sorted((out / 'fast-independent' / language / key).glob('*'))
    if not attempts:
        emit(dict(language=language, revision=key, status='missing'))
        return False
    work = attempts[-1]
    artifact = work / 'artifact'
    gold = out / 'gold'
    expected = [(key, p4.VA)]
    if key in ALTERNATES:
        expected.append((ALTERNATES[key], out / 'books/fast-data'))
    passed = True
    for label, book in expected:
        try:
            recorded = p4.e.read(work / (label + '.json'))
            p4.require(passed, 'shipped report must pass before alternate book', label)
            p4.require(recorded['build']['exit'] == recorded['execution']['exit'] == 0,
                       'unsuccessful fast build or run', label)
            identity = artifact_identity(artifact, language, p4.require)
            p4.require(identity == recorded['artifacts'], 'fast artifact changed since verification', label)
            proof = edit_proof(artifact, language, key, p4.require)
            report = work / label
            accepted = check.validate(report, label, gold=gold)
            p4.require(accepted['input'] == p4.fingerprint(book), 'raw book changed since verification', label)
            worker = worker_receipt(recorded['execution'], p4.require, recorded.get('worker_index', -1))
            check_runtime_receipt(language, worker, artifact, report, book, accepted, p4.require)
            row = dict(language=language, revision=key, key=label, build_identity=digest(work / (label + '.json')),
                       edit_proof=proof, same_built_artifact=True,
                       same_loaded_module=recorded.get('same_loaded_module', False), **accepted)
        except Exception as error:
            row = dict(language=language, revision=key, key=label, status='failed', reason=str(error))
            passed = False
        emit(row)
    return passed


def faults(out, p4, language, key, timeout):
    options = sorted((out / 'fast-independent' / language / key).glob('*'))
    if not options:
        emit(dict(language=language, revision=key, status='missing', reason='No independent bridge build'))
        return False
    original = options[-1] / 'artifact'
    initial = artifact_identity(original, language, p4.require)
    work = out / 'fast-faults' / language / key / str(time.time_ns())
    work.mkdir(parents=True)
    book = work / 'altered-book'
    regressions.copy_book(p4.VA, book)
    cases = [('transposed layout', 'data.json'), ('changed references', 'refs.json')]
    paths = ('plan.json', 'worker/Model.g.cs') if language == 'cs' else ('layout-plan.json', 'model_f64.jl')
    cases.extend(('changed build artifact', path) for path in paths)
    passed = True
    for i, (name, filename) in enumerate(cases):
        scratch = work / f'fault-{i}'
        scratch.mkdir()
        report = scratch / 'report'
        candidate, inputs = original, book
        if name == 'changed build artifact':
            candidate, inputs = scratch / 'artifact', p4.VA
            shutil.copytree(original, candidate, copy_function=os.link)
            file = candidate / filename
            contents = file.read_bytes()
            file.unlink()
            file.write_bytes(contents + b'\n ')
        else:
            file = book / filename
            original_bytes = file.read_bytes()
            metadata = json.loads(original_bytes)
            if name == 'transposed layout':
                metadata['wd_amount_array']['shape'].reverse()
            else:
                metadata['refs']['phi_glwb_curr']['value'] = (0.03).hex()
            file.write_text(json.dumps(metadata))
        stamp = run(worker_command(language, candidate, inputs, report), scratch, 'run', timeout, out)
        logs = ''.join(Path(stamp[field]).read_text() for field in ('stdout', 'stderr'))
        diagnostic = re.search(r'differ: byte|FAILED|changed|schema|prepared (?:VA contract|layout|references)',
                               logs, re.IGNORECASE)
        status = stamp['exit'] != 0 and not report.exists() and bool(diagnostic)
        emit(dict(language=language, revision=key, fault=name, file=filename, execution=stamp,
                  status='safe-refusal' if status else 'failed', diagnostic=logs[:600]))
        passed &= status
        if name != 'changed build artifact':
            file.write_bytes(original_bytes)
        p4.require(artifact_identity(original, language, p4.require) == initial, 'fault modified original artifact')
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('reference', 'verify', 'audit', 'faults'))
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--language', choices=('cs', 'jl'), action='append')
    parser.add_argument('--case', choices=CASES, action='append')
    parser.add_argument('--timeout', type=float, default=900)
    args = parser.parse_args()
    out = args.out.resolve()
    os.environ.update(POC4_BOOKS=str(out / 'books'), POC4_GOLD=str(out / 'gold'), TMPDIR=str(out))
    sys.path.insert(0, str(TRIAL / 'eval'))
    import check
    import reference as p4
    if args.action == 'reference':
        build_truth(out, p4)
        return 0
    if args.action == 'audit':
        passed = [audit_case(out, check, p4, lang, key) for lang in args.language or ('cs', 'jl')
                  for key in args.case or CASES]
        return int(not all(passed))
    if args.action == 'faults':
        passed = [faults(out, p4, lang, key, args.timeout) for lang in args.language or ('cs', 'jl')
                  for key in args.case or ('amount2-2',)]
        return int(not all(passed))
    passed = [cases(out, check, p4, lang, key, args.timeout)
              for lang in args.language or ('cs', 'jl') for key in args.case or CASES]
    return int(not all(passed))


if __name__ == '__main__':
    raise SystemExit(main())
