#!/usr/bin/env python3
"""Generate truth, launch native candidates and validate complete PoC 5 reports."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
from threading import Lock
import time

from regressions import ACTIVE_EXTENSION, DISTINCT, DORMANT_EXTENSION, EXTENSIONS, EXTRA, EXTRA_INPUTS
import regressions

HERE = Path(__file__).resolve().parent
POC5 = HERE.parent
TRIAL = POC5.parent / 'end-to-end-trial'
PUBLIC = tuple('''ulsg-base myga-base myga-transfer base-2 amount2-2 annual-2 annual-3 lag1-2 lag2-2 month1-2 month2-2
amount1-2 quarter-2 quarter-3 quarterdoc-2 quarterdoc-3 credit-2 credit-3 credit-4
withdrawal-2 current-2 guard-2 preissue-2 override-2 restore-2 fee-2 h1-2 h2-2 h2-3
new1-2 new2-2'''.split())
MODES = ('recursive', 'cpu')
LANGUAGES = ('cs', 'jl')
PRINT_LOCK = Lock()
SOURCE_REFUSAL = re.compile(r'[^\n]+\.jl:\d+: Cell \w+: [^\n]+|[^\n]+\.cs: \(\d+,\d+\)-\(\d+,\d+\): [^\n]+')


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def emit(row):
    with PRINT_LOCK:
        print(json.dumps(row, sort_keys=True), flush=True)


def check_archived_matrix(check):
    verified = rows(TRIAL / 'evidence/verified.jsonl')
    changed = rows(TRIAL / 'evidence/changes.jsonl')
    expected = [(mode, case) for case in PUBLIC for mode in MODES]
    for language in LANGUAGES:
        reports = [r for r in verified + changed if r['route'] == language]
        check.exact_set(expected, [(row['mode'], row['key']) for row in reports])


def reference(out, resume, p4, check, selection=None):
    check_archived_matrix(check)
    gold, books = out / 'gold', out / 'books'
    if not resume or any(not (gold / (case + '.npz')).is_file() or
                         not (gold / (case + '.json')).is_file() for case in PUBLIC):
        receipts = out / 'receipts/p4-oracle.jsonl'
        receipts.parent.mkdir(exist_ok=True)
        with receipts.open('w') as stream:
            subprocess.run(['bash', 'eval/replay.sh', 'reference'], cwd=TRIAL,
                           env=dict(os.environ, PATH=f'{Path(sys.executable).parent}:{os.environ["PATH"]}'),
                           stdout=stream, check=True)
    prior = [row for name in ('oracle', 'change1', 'change2')
             for row in rows(TRIAL / 'eval/evidence' / (name + '.jsonl'))]
    check.exact_set(PUBLIC, [row['key'] for row in prior])
    for archived in prior:
        regenerated = p4.e.read(gold / (archived['key'] + '.json'))
        p4.require(regenerated == archived, 'regenerated oracle differs from pinned archive', archived['key'])
        emit(regenerated)
    if not resume or any(not (books / book / 'data').is_dir() for book in EXTRA_INPUTS.values()):
        for book in EXTRA_INPUTS.values():
            folder = books / book
            if folder.exists():
                shutil.rmtree(folder)
        regressions.build(books, p4.VA, p4.require)
    selected_extra = [key for key in selection if key in (*EXTRA, *EXTENSIONS)] if selection else EXTRA
    for key in selected_extra:
        metadata = gold / (key + '.json')
        if resume and metadata.is_file() and (gold / (key + '.npz')).is_file():
            row = json.loads(metadata.read_text())
            p4.require(row['inputs'] == p4.fingerprint(book_path(key, books, p4)), 'stale oracle input', key)
        else:
            row = regressions.generate(key, books, gold, p4)
        emit(row)


def product(key):
    return key.split('-', 1)[0] if key.startswith(('myga-', 'ulsg-')) else 'va'


def book_path(key, books, p4):
    if key in EXTRA_INPUTS:
        return books / EXTRA_INPUTS[key]
    if key == 'h2-3':
        return books / 'h2'
    if key.endswith(('-3', '-4')):
        return books / key[-1]
    return p4.PLATFORM / 'round2' / {'va': 'va-inputs', 'myga': 'myga-inputs',
                                    'ulsg': 'unseen-inputs'}[product(key)]


def candidate_key(key):
    replacements = {DISTINCT: 'new1-2', ACTIVE_EXTENSION: DORMANT_EXTENSION}
    return replacements.get(key, key.removesuffix('-alternate'))


def alternate(key):
    return key.endswith('-alternate') or key == ACTIVE_EXTENSION


def cs_revision(key):
    if key in ('myga-base', 'myga-transfer', 'ulsg-base'):
        return key
    return key.rsplit('-', 1)[0]


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def artifact_files(language, path):
    names = ('Policy.dll', 'Source.cs', 'plan.json') if language == 'cs' else (
        'artifact.sha256', 'revision.jl', 'report.jl')
    return {name: digest(path / name) for name in names if (path / name).is_file()}


def snapshot(language):
    root = POC5 / language
    paths = sorted(path for path in root.rglob('*') if path.is_file() and
                   path.suffix in ('.cs', '.csproj', '.json', '.jl', '.sh', '.patch') and
                   not (set(path.relative_to(root).parts) & {'obj', 'bin', 'evidence'}))
    return {path.relative_to(root).as_posix(): digest(path) for path in paths}


def launcher(out, work, language, mode, key, book, cs_driver=None):
    revision = candidate_key(key)
    env = dict(os.environ, POC5_BOOKS=str(out / 'books'), POC4_BOOKS=str(out / 'books'),
               TMPDIR=str(work), OPENBLAS_NUM_THREADS='1')
    for name in ('POC4_HOME', 'POC4_GOLD', 'POC4_OUT', 'POC5_HOME', 'POC5_GOLD'):
        env.pop(name, None)
    command = ['bash', str(POC5 / language / 'replay.sh')]
    if language == 'cs':
        mount = out / 'runs/cs' / mode / cs_revision(revision)
        env.update(POC5_OUT=str(mount), CS_MODE=mode, CS_REPORT='full')
        env.pop('CS_REUSE', None)
        env.pop('CS_BOOK', None)
        env.pop('CS_EDIT', None)
        env.pop('CS_CACHE', None)
        env.pop('CS_REUSE_DRIVER', None)
        env.pop('CS_ISOLATE', None)
        if key in EXTRA_INPUTS or key == ACTIVE_EXTENSION:
            env['CS_BOOK'] = str(book)
            if alternate(key):
                env['CS_REUSE'] = '1'
            else:
                # The distinct book is independent of the primary new1 invocation.
                mount = out / 'runs/cs' / mode / key
                env['POC5_OUT'] = str(mount)
        if cs_driver is not None and 'CS_BOOK' not in env:
            env['CS_REUSE_DRIVER'] = str(cs_driver)
        command.append(cs_revision(revision))
        report_key = revision if key != DISTINCT else 'new1-2'
        report = mount / 'cs' / mode / report_key
        artifacts = mount / 'cs/artifacts' / mode / cs_revision(revision)
    else:
        report, artifacts = work / 'report', work / 'artifacts'
        env['POC5_JULIA_ARTIFACTS'] = str(artifacts)
        env.pop('POC5_JULIA_EDIT', None)
        julia_case = 'new1-3' if key == DISTINCT else revision
        if key in EXTENSIONS:
            baseline = out / 'latest/jl/recursive/base-2.json'
            original = json.loads(baseline.read_text())
            edit = work / 'revision.jl'
            source = out / original['attempt'] / 'artifacts/revision.jl'
            shutil.copyfile(source, edit)
            diff = HERE / 'patches' / (cs_revision(key) + '.jl.patch')
            subprocess.run(['patch', '--batch', '--forward', str(edit), '--input', str(diff)],
                           stdout=subprocess.DEVNULL, check=True)
            env['POC5_JULIA_EDIT'] = str(edit)
            julia_case = 'base-3' if key == ACTIVE_EXTENSION else 'base-2'
        command.extend(['verify', julia_case, mode, str(report)])
        if key in EXTRA_INPUTS:
            command.append(str(book / 'data'))
    return command, env, report, artifacts


def cs_running_identity(stdout, row, check):
    reports = [json.loads(line) for line in stdout.read_text().splitlines() if line.startswith('{')]
    key = candidate_key(row['key'])
    report, = [r for r in reports if r.get('key') == key and r.get('mode') == row['mode']]
    for attribute, path in (('source', 'Source.cs'), ('image', 'Policy.dll'), ('plan', 'plan.json')):
        check.require(report[attribute].lower() == row['artifacts'][path], 'different running artifact', path)
    check.require(report['mvid'] and report['method'], 'missing runtime method identity')
    check.require({k: report[k].lower() for k in check.FILES} == row['hashes'], 'different running output')
    return report


def demand_poison(language, artifacts, stdout, row, check):
    if language == 'cs':
        running = row['running']
        for field, name in (('formulas', 'Formulas.cs'), ('generated', 'Generated.cs')):
            check.require(running[field].lower() == digest(artifacts / name), 'unbound poison source', name)
        formulas = (artifacts / 'Formulas.cs').read_text()
        count = formulas.count('throw new System.InvalidOperationException("Demand path reached in scheduled projection:')
        check.require(count > 0, 'scheduled image has no demand poison')
        plan = json.loads((artifacts / 'plan.json').read_text())
        check.require(plan['mode'] == 'scheduled' and plan['order'], 'missing scheduled phases')
        return dict(poisoned_methods=count, scheduled_instances=len(plan['order']),
                    formulas=running['formulas'], generated=running['generated'])
    proofs = [json.loads(line) for line in stdout.read_text().splitlines() if line.startswith('{')]
    proof, = [item for item in proofs if 'demand_cell_methods' in item]
    check.require(proof['demand_cell_methods'] == 0 and proof['cells_audited'] > 0 and
                  proof['scheduled_instances'] > 0, 'Julia scheduled build did not omit demand methods')
    check.require(proof['artifact_sha256'] == (artifacts / 'artifact.sha256').read_text().strip(),
                  'Julia poison evidence has different artifact identity')
    return proof


def failure_details(error, metadata):
    detail = dict(status='failed', reason=str(error))
    if not isinstance(error, ValueError) or not error.args:
        return detail
    issue = error.args[0]
    if not isinstance(issue, tuple) or len(issue) != 6 or not isinstance(issue[3], tuple):
        return detail
    output, field, count, index, expected, actual = issue
    detail['mismatch'] = dict(output=output, field=field, count=count, policy=metadata['ids'][index[0]],
                              month=index[-1] if len(index) == 3 else None,
                              expected=repr(expected), actual=repr(actual))
    return detail


def attempt(out, language, mode, key, check, p4, timeout, poison=False, cs_driver=None,
            driver_snapshot=None):
    work = out / 'attempts' / language / mode / key / str(time.time_ns())
    work.mkdir(parents=True)
    row = dict(language=language, mode=mode, key=key, reviewer_snapshot=snapshot(language))
    gold = out / 'gold'
    oracle = None
    try:
        metadata = gold / (key + '.json')
        row['oracle'] = digest(metadata)
        oracle = p4.e.read(metadata)
        book = book_path(key, out / 'books', p4)
        row['input'] = p4.fingerprint(book)
        row['book_schema'] = {name: digest(book / name) for name in ('data.json', 'refs.json', 'results.json')}
        p4.require(row['input'] == oracle['inputs'], 'stale oracle input', key)
        command, env, report, artifacts = launcher(out, work, language, mode, key, book, cs_driver)
        if 'CS_REUSE_DRIVER' in env:
            row['staged_driver'] = {name: digest(cs_driver / name)
                                    for name in ('bin/Trial.dll', 'source.sha256', 'inputs.sha256', 'host.sha256')}
            row['reviewer_snapshot'] = driver_snapshot
            names = {'va-inputs': 'va', 'myga-inputs': 'myga', 'unseen-inputs': 'ulsg'}
            staged_book = cs_driver / 'books' / names.get(book.name, book.name)
            p4.require(p4.fingerprint(staged_book) == row['input'], 'staged driver raw book differs', key)
            p4.require(digest(staged_book / 'refs.json') == row['book_schema']['refs.json'],
                       'staged driver reference schema differs', key)
        row['command'], row['attempt'] = command, str(work.relative_to(out))
        if language == 'cs' and key.endswith(('-3', '-4')) and key != DISTINCT:
            same_revision = out / 'latest' / language / mode / (cs_revision(key) + '-2.json')
            if same_revision.is_file() and reusable(out, p4.e.read(same_revision), check, p4):
                env['CS_REUSE'] = '1'
                row['reuse'] = str(same_revision.relative_to(out))
        if report.is_dir():
            shutil.rmtree(report)
        row['artifacts_before'] = artifact_files(language, artifacts)
        start = time.perf_counter()
        with (work / 'stdout.log').open('w') as stdout, (work / 'stderr.log').open('w') as stderr:
            proc = subprocess.Popen(command, env=env, stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                exit_code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                raise
        row.update(exit=exit_code, wall_s=time.perf_counter()-start)
        if exit_code:
            detail = (work / 'stderr.log').read_text(errors='replace')
            if (work / 'stdout.log').stat().st_size:
                detail += (work / 'stdout.log').read_text(errors='replace')
            refusal = SOURCE_REFUSAL.search(detail) if mode == 'cpu' else None
            if refusal and not report.exists():
                row.update(status='safe-refusal', reason=refusal.group(0))
            else:
                row.update(status='failed' if report.is_dir() else 'no-report', reason=detail[-1200:])
            return row
        destination = work / 'report'
        if report != destination:
            shutil.move(report, destination)
        artifact_copy = work / 'artifacts'
        if artifacts != artifact_copy and artifacts.is_dir():
            shutil.copytree(artifacts, artifact_copy)
        row['artifacts'] = artifact_files(language, artifact_copy)
        p4.require(len(row['artifacts']) == 3, 'incomplete candidate artifact receipt')
        row.update(check.validate(destination, key, gold=gold))
        if language == 'cs':
            row['running'] = cs_running_identity(work / 'stdout.log', row, check)
        if poison:
            row['demand_proof'] = demand_poison(language, artifact_copy, work / 'stdout.log', row, check)
            row['poisoned_demand'] = True
        if alternate(key):
            shipped = out / 'latest' / language / mode / (candidate_key(key) + '.json')
            earlier = json.loads(shipped.read_text())
            p4.require(earlier['status'] == 'pass', 'alternate requires verified shipped report')
            fields = ('revision.jl',) if language == 'jl' and key == ACTIVE_EXTENSION else row['artifacts']
            p4.require(len(row['artifacts']) == 3 and all(
                row['artifacts'][name] == earlier['artifacts'][name] for name in fields),
                       'alternate changed or lacks build identity')
            row['shipped_identity'] = earlier['attempt']
    except Exception as exc:
        row.update(failure_details(exc, oracle) if oracle else dict(status='failed', reason=str(exc)))
    finally:
        (work / 'receipt.json').write_text(json.dumps(row, sort_keys=True))
    return row


def reusable(out, row, check, p4, *, current_source=True, poison=False):
    if row['status'] != 'pass':
        return False
    if current_source and row['reviewer_snapshot'] != snapshot(row['language']):
        return False
    gold = out / 'gold'
    folder = out / row['attempt']
    try:
        current = check.validate(folder / 'report', row['key'], gold=gold)
        if poison:
            if not row.get('poisoned_demand'):
                return False
            proof = demand_poison(row['language'], folder / 'artifacts', folder / 'stdout.log', row, check)
            if proof != row.get('demand_proof'):
                return False
        return (all(current[k] == row[k] for k in ('oracle', 'input', 'hashes')) and
                current['input'] == p4.fingerprint(book_path(row['key'], out / 'books', p4)) and
                all(digest(book_path(row['key'], out / 'books', p4) / name) == checksum
                    for name, checksum in row['book_schema'].items()) and
                artifact_files(row['language'], folder / 'artifacts') == row['artifacts'])
    except (OSError, KeyError, ValueError):
        return False


def verify(args, out, p4, check):
    check_archived_matrix(check)
    cases = args.case or (*PUBLIC, *EXTRA)
    selected = [k for k in cases if not args.product or product(k) in args.product]
    languages, modes = args.language or LANGUAGES, args.mode or MODES
    p4.require(selected, 'empty verification selection')
    cs_driver = args.cs_driver.resolve() if args.cs_driver else None
    driver_snapshot = None
    if cs_driver:
        p4.require('cs' in languages, '--cs-driver requires the C# candidate')
        subprocess.run(['sha256sum', '--check', '--status', str(cs_driver / 'source.sha256')],
                       cwd=POC5 / 'cs', check=True)
        subprocess.run(['sha256sum', '--check', '--status', str(cs_driver / 'host.sha256')],
                       cwd=cs_driver, check=True)
        for line in (cs_driver / 'inputs.sha256').read_text().splitlines():
            expected, path = line.split('  ', 1)
            staged = cs_driver / path
            fixture = path.startswith('books/') or staged.suffix == '.json'
            if fixture or staged.exists():
                p4.require(digest(staged) == expected, 'staged driver input digest differs', path)
        driver_snapshot = snapshot('cs')
    tasks = {}
    for language in languages:
        for mode in modes:
            for key in selected:
                revision = cs_revision(candidate_key(key))
                tasks.setdefault((language, mode, revision), []).append(key)

    def run_group(language, mode, keys):
        failures = 0
        poison = args.poison and mode == 'cpu'
        for key in sorted(keys, key=alternate):
            latest = out / 'latest' / language / mode / (key + '.json')
            if alternate(key):
                shipped = latest.with_name(candidate_key(key) + '.json')
                if not shipped.is_file() or not reusable(out, p4.e.read(shipped), check, p4,
                                                         current_source=False, poison=poison):
                    emit(dict(language=language, mode=mode, key=key, status='skipped',
                              reason='Requires a verified shipped report from the same revision'))
                    failures += 1
                    continue
            previous = p4.e.read(latest) if args.resume and latest.is_file() else None
            if previous and reusable(out, previous, check, p4, poison=poison):
                row = dict(previous, resumed=True)
            else:
                row = attempt(out, language, mode, key, check, p4, args.timeout, poison=poison,
                              cs_driver=cs_driver, driver_snapshot=driver_snapshot)
                latest.parent.mkdir(parents=True, exist_ok=True)
                latest.write_text(json.dumps(row, sort_keys=True))
            emit(row)
            failures += row['status'] != 'pass'
        return failures

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending = [pool.submit(run_group, language, mode, keys)
                   for (language, mode, _), keys in tasks.items()]
        failures = sum(task.result() for task in as_completed(pending))
    return int(bool(failures))


def audit(args, out, p4, check):
    check_archived_matrix(check)
    wanted = args.case or (*PUBLIC, *EXTRA)
    count = 0
    for language in args.language or LANGUAGES:
        for mode in args.mode or MODES:
            groups = {'primary': {}, 'additional': {}}
            for key in wanted:
                if args.product and product(key) not in args.product:
                    continue
                latest = out / 'latest' / language / mode / (key + '.json')
                if latest.is_file():
                    row = p4.e.read(latest)
                    status = row['status']
                    if status == 'no-report' and mode == 'cpu':
                        work = out / row['attempt']
                        if any(SOURCE_REFUSAL.search((work / log).read_text(errors='replace'))
                               for log in ('stdout.log', 'stderr.log') if (work / log).is_file()):
                            status = 'safe-refusal'
                    poison = args.poison and mode == 'cpu'
                    if status == 'pass' and poison and not row.get('poisoned_demand'):
                        status = 'unpoisoned'
                    if status == 'pass' and args.resume and not reusable(out, row, check, p4, poison=poison):
                        status = 'stale'
                else:
                    status = 'missing'
                groups['primary' if key in PUBLIC else 'additional'].setdefault(status, []).append(key)
                count += status != 'pass'
            emit(dict(language=language, mode=mode, **groups))
    return int(bool(count))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('reference', 'verify', 'faults', 'isolate', 'audit', 'boundaries'))
    parser.add_argument('--out', type=Path, default=Path(os.environ.get('POC5_HOME', 'poc5-run')))
    parser.add_argument('--case', action='append', choices=(*PUBLIC, *EXTRA, *EXTENSIONS))
    parser.add_argument('--cs-driver', type=Path, help='reuse a source- and inputs-verified compiled C# host')
    parser.add_argument('--language', action='append', choices=LANGUAGES)
    parser.add_argument('--mode', action='append', choices=MODES)
    parser.add_argument('--product', action='append', choices=('va', 'myga', 'ulsg'))
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--poison', action='store_true', help='require executed demand-poison proof for CPU reports')
    parser.add_argument('--jobs', type=int, default=1)
    parser.add_argument('--timeout', type=float, default=300)
    args = parser.parse_args()
    for name in ('case', 'language', 'mode', 'product'):
        values = getattr(args, name) or []
        if len(set(values)) != len(values):
            parser.error(f'duplicate --{name}')
    if args.jobs < 1 or args.timeout <= 0:
        parser.error('--jobs and --timeout must be positive')
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    os.environ.update(POC4_HOME=str(out), POC4_BOOKS=str(out / 'books'),
                      POC4_GOLD=str(out / 'gold'), TMPDIR=str(out))
    sys.path.insert(0, str(TRIAL / 'eval'))
    import check
    import reference as p4
    if args.action == 'reference':
        reference(out, args.resume, p4, check, args.case)
        return 0
    if args.action == 'faults':
        import verify_faults
        return verify_faults.run(args, out, check, p4)
    if args.action == 'isolate':
        import verify_isolation
        return verify_isolation.run(args, out, check, p4)
    if args.action == 'audit':
        return audit(args, out, p4, check)
    if args.action == 'boundaries':
        import verify_boundaries
        return verify_boundaries.run(args, out, p4)
    return verify(args, out, p4, check)


if __name__ == '__main__':
    raise SystemExit(main())
