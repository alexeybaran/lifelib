"""Independent build from an allowlist in a networkless mount namespace."""

import gzip
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

from verify import (LANGUAGES, MODES, POC5, artifact_files, book_path, cs_revision,
                    cs_running_identity, demand_poison, digest, emit, product)

SAFE_TYPES = {'.cs', '.csproj', '.jl', '.sh', '.json', '.patch'}
FORBIDDEN_EXEC = re.compile(r'execve\("[^"\n]*/(?:python[\d.]*|g\+\+|clang\+\+|modelx|pilot)"')


def stage(language, key, src, out, p4):
    study = src / 'study'
    selected = product(key)
    target = study / POC5.name / language
    target.mkdir(parents=True)
    for path in (POC5 / language).iterdir():
        if path.is_file() and path.suffix in SAFE_TYPES:
            shutil.copyfile(path, target / path.name)
    if (POC5 / language / 'models').is_dir():
        shutil.copytree(POC5 / language / 'models', target / 'models',
                        ignore=shutil.ignore_patterns('*.bin', '*.py', '*.cpp', '*schedule*'))
    fixtures = study / 'native-study/fixtures'
    fixtures.mkdir(parents=True)
    for path in (POC5.parent / 'native-study/fixtures').glob('*.json'):
        shutil.copyfile(path, fixtures / path.name)
    native = study / 'native-study' / ('cs' if language == 'cs' else 'julia/models')
    native.mkdir(parents=True)
    dependency = 'InputBook.cs' if language == 'cs' else selected + '.jl'
    shutil.copyfile(POC5.parent / native.relative_to(study) / dependency, native / dependency)
    (study / 'verified').mkdir()
    shutil.copyfile(POC5.parent / 'verified/contract.json', study / 'verified/contract.json')

    def stage_book(source, destination):
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source / 'data', destination / 'data')
        for name in ('data.json', 'refs.json', 'results.json'):
            shutil.copyfile(source / name, destination / name)

    aliases = {'va': 'va-inputs', 'myga': 'myga-inputs', 'ulsg': 'unseen-inputs'}
    flavor = aliases[selected]
    stage_book(POC5.parent / 'round2' / flavor, study / 'round2' / flavor)
    for label in ('3', '4', 'h2'):
        book = out / 'books' / label
        if book.is_dir():
            stage_book(book, src / 'books' / label)
    return target / 'replay.sh'


def verify_isolated(language, mode, key, out, check, p4, timeout, poison=False):
    work = out / 'isolation' / language / mode / key / str(time.time_ns())
    src, dest = work / 'input', work / 'output'
    dest.mkdir(parents=True)
    candidate = stage(language, key, src, out, p4)
    runtime = 'dotnet' if language == 'cs' else 'julia'
    path = os.environ.get('STUDY_' + runtime.upper()) or shutil.which(runtime)
    p4.require(path, 'runtime unavailable', runtime)
    path = Path(path).resolve()
    sdk = path.parent if runtime == 'dotnet' else path.parents[1]
    arguments = [
        'bwrap', '--unshare-net', '--unshare-pid', '--die-with-parent', '--clearenv',
        '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib', '/lib',
        '--symlink', 'usr/lib64', '/lib64', '--ro-bind', '/etc', '/etc',
        '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp',
        '--ro-bind', str(sdk), '/sdk', '--ro-bind', str(src), '/source', '--bind', str(dest), '/run',
        '--chdir', '/run', '--setenv', 'HOME', '/run', '--setenv', 'TMPDIR', '/run',
        '--setenv', 'PATH', '/sdk:/sdk/bin:/usr/bin', '--setenv', 'OPENBLAS_NUM_THREADS', '1',
        '--setenv', 'POC5_OUT', '/run', '--setenv', 'CS_MODE', mode,
        '--setenv', 'POC4_BOOKS', '/source/books', '--setenv', 'POC5_BOOKS', '/source/books',
        '--setenv', 'STUDY_JULIA', '/sdk/bin/julia', '--setenv', 'POC5_JULIA_ARTIFACTS', '/run/artifacts',
        '/usr/bin/strace', '-f', '-qq', '-e', 'trace=%file,%process,%network', '-o', '/run/trace.log',
        '/usr/bin/bash', '/source/' + candidate.relative_to(src).as_posix(),
    ]
    if language == 'cs':
        arguments.append(cs_revision(key))
        report = dest / 'cs' / mode / key
        artifacts = dest / 'cs/artifacts' / mode / cs_revision(key)
    else:
        arguments.extend(['verify', key, mode, '/run/report'])
        report, artifacts = dest / 'report', dest / 'artifacts'
    begin = time.perf_counter()
    with (work / 'stdout.log').open('w') as stdout, (work / 'stderr.log').open('w') as stderr:
        result = subprocess.run(arguments, stdout=stdout, stderr=stderr, timeout=timeout)
    row = dict(language=language, mode=mode, key=key, scratch=str(work), exit=result.returncode,
               wall_s=time.perf_counter()-begin, sandbox=arguments, input=p4.fingerprint(book_path(key, out / 'books', p4)))
    try:
        p4.require(result.returncode == 0, 'isolated command failed', (work / 'stderr.log').read_text()[-1600:])
        trace = dest / 'trace.log'
        trace_lines = trace.read_text(errors='replace').splitlines()
        external = [line for line in trace_lines if FORBIDDEN_EXEC.search(line) and line.endswith('= 0')]
        p4.require(not external, 'foreign executable observed', external[:3])
        accepted = check.validate(report, key, gold=out / 'gold')
        p4.require(accepted['input'] == row['input'], 'incorrect bound input')
        row.update(accepted, artifacts=artifact_files(language, artifacts), trace=digest(trace),
                   trace_events=len(trace_lines),
                   inputs={p.relative_to(src).as_posix(): digest(p) for p in src.rglob('*') if p.is_file()})
        p4.require(len(row['artifacts']) == 3, 'incomplete isolated artifact receipt')
        if language == 'cs':
            row['running'] = cs_running_identity(work / 'stdout.log', row, check)
        if poison:
            row['demand_proof'] = demand_poison(language, artifacts, work / 'stdout.log', row, check)
            row['poisoned_demand'] = True
        with trace.open('rb') as raw, (dest / 'trace.log.gz').open('wb') as packed:
            with gzip.GzipFile(fileobj=packed, mode='wb', mtime=0) as compressed:
                shutil.copyfileobj(raw, compressed)
        trace.unlink()
    except (OSError, ValueError) as error:
        row.update(status='failed', reason=str(error))
    emit(row)
    return row['status'] != 'pass'


def run(args, out, check, p4):
    failures = 0
    for language in args.language or LANGUAGES:
        for mode in args.mode or MODES:
            for key in args.case or ['amount2-2', 'new1-2']:
                if key not in ('base-2', 'amount2-2', 'new1-2'):
                    raise ValueError(f'Unsupported isolated case {key}')
                failures += verify_isolated(language, mode, key, out, check, p4, args.timeout,
                                            poison=args.poison and mode == 'cpu')
    return int(bool(failures))
