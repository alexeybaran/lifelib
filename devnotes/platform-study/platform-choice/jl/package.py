"""Rebuild the transfer projection inside a relocated Julia runtime, fully offline."""
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stage(root):
    subprocess.run(['bash', HERE / 'stage.sh', root], check=True)
    src = root / 'native-performance-recovery/jl'
    loader = (src / 'replay.sh').read_text().split('cd "$stage"')[0]
    loader += """
mkdir -p "$PACKAGE/models"
cp "$stage"/{schema,refs,inline,outputs,shape,discrete,*.jl} "$PACKAGE"
cp "$stage/models/myga.jl" "$PACKAGE/models"
"""
    (src / 'package.sh').write_text(loader)
    package = root / 'bundle'
    env = dict(os.environ, PACKAGE=str(package), POC5_JULIA_SCRATCH=str(root))
    env.pop('POC5_JULIA_EDIT', None)
    julia = Path(shutil.which('julia')).resolve()
    env['STUDY_JULIA'] = str(julia)
    subprocess.run(['bash', src / 'package.sh', 'verify', 'myga-transfer', 'cpu', root / 'out'],
                   env=env, check=True)
    (package / 'data').mkdir()
    runtime = julia.parents[1]
    if not (runtime / 'lib/julia').is_dir() or runtime in (Path('/usr'), Path('/usr/local')):
        raise ValueError('requires a self-contained Julia distribution')
    shutil.copytree(runtime, package / 'runtime', symlinks=True)
    rows = []
    for path in sorted(package.rglob('*')):
        name = path.relative_to(package).as_posix()
        if path.is_symlink():
            rows.append((name, 0, 'link ' + os.readlink(path)))
        elif path.is_file():
            rows.append((name, path.stat().st_size, digest(path)))
    manifest = json.dumps(rows).encode()
    print(json.dumps(dict(manifest=hashlib.sha256(manifest).hexdigest(),
                          entries=len(rows), bytes=sum(r[1] for r in rows),
                          host='Linux x86_64, system libraries in /usr/lib and /usr/lib64')))
    target = root / 'relocated'
    package.rename(target)
    return target, manifest


def command(target, inputs, out, case='myga-transfer', mode='cpu', dest='/out', extra=()):
    return ['bwrap', '--unshare-net', '--unshare-pid', '--die-with-parent', '--clearenv',
               '--ro-bind', '/usr/lib', '/usr/lib', '--symlink', 'usr/lib', '/lib',
               '--ro-bind', '/usr/lib64', '/usr/lib64', '--symlink', 'usr/lib64', '/lib64',
               '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp',
               '--ro-bind', target, '/app', '--ro-bind', inputs, '/app/data',
               '--bind', out, '/out', '--chdir', '/app',
               '--setenv', 'JULIA_DEPOT_PATH', '/tmp/depot:', '--setenv', 'HOME', '/tmp',
               '--setenv', 'OPENBLAS_NUM_THREADS', '1', *extra,
               '/app/runtime/bin/julia', '--threads=1', '-O3', '--startup-file=no',
               'main.jl', 'verify', case, mode, 'myga', dest]


def identities(target, artifacts, mode):
    def identity(report, driver=target / "main.jl"):
        # Reconstruct the exact input to P5 main.jl's identity digest.
        fields = [(target / 'models/myga.jl').read_bytes(),
                  (artifacts / 'revision.jl').read_bytes(), report,
                  (target / 'NativeCells.jl').read_bytes(), driver.read_bytes(),
                  (target / 'loop.jl').read_bytes() + (target / 'clock.jl').read_bytes() if mode == 'cpu' else b'']
        return hashlib.sha256(b'\0'.join(fields)).hexdigest()

    original = (artifacts / 'report.jl').read_bytes()
    before = (artifacts / 'artifact.sha256').read_text().strip()
    if mode == 'recursive' and before != identity(original):
        # The earliest recursive screens predate the CPU-only Base.keys repair.
        old = STUDY / 'native-performance-recovery/jl/main.jl'
        if identity(original, old) != before:
            raise ValueError('unknown original driver')
        if old.read_bytes().replace(b', keys(m.DEFINITIONS)', b', Base.keys(m.DEFINITIONS)') != (target / 'main.jl').read_bytes():
            raise ValueError('unexpected driver change')
    elif before != identity(original):
        raise ValueError('artifact drift before relocation')
    # Julia retains absolute path comments from @inbounds. The only allowed
    # difference is the exact path in those comments after mounting at /app.
    moved = re.sub(rb'#= /[^\n]*?/((?:loop|main)\.jl):(?=[0-9]+ =#)', rb'#= /app/\1:', original)
    return before, identity(moved)


def run(home, root):
    target, manifest = stage(root)
    (home / 'julia-package-manifest.json').write_bytes(manifest)
    book = STUDY / 'round2/myga-inputs'
    expected = np.load(home / 'gold/myga-transfer.npz')
    artifacts = home / 'screen/J/myga-transfer/cpu/artifacts'

    original, moved = identities(target, artifacts, 'cpu')
    print(json.dumps(dict(screen=original, expected_at_mount=moved)), flush=True)
    size = len(expected['ids'])
    for name, order in [('shipped', np.arange(size)), ('reversed', np.arange(size)[::-1])]:
        inputs, out = root / name, root / (name + '-out')
        shutil.copytree(book / 'data', inputs)
        out.mkdir()
        for key, spec in json.loads((book / 'data.json').read_text()).items():
            if spec.get('shape', [0])[0] == size:
                path = inputs / (key + '.bin')
                data = np.fromfile(path, spec['dtype']).reshape(spec['shape'], order='F')
                data[order].ravel(order='F').tofile(path)
        # Expose only runtime libraries, package, raw table and empty output.
        cmd = command(target, inputs, out)
        start = time.monotonic()
        with tempfile.TemporaryFile(mode='w+') as stream:
            with subprocess.Popen(cmd, stdout=stream) as child:
                _, status, usage = os.wait4(child.pid, 0)
                child.returncode = os.waitstatus_to_exitcode(status)
                if child.returncode:
                    raise RuntimeError(f'Julia launch failed with exit {child.returncode}')
            stream.seek(0)
            row = json.loads(stream.readline())
        seconds = time.monotonic() - start
        if row['artifact_sha256'] != moved or row['demand_cell_methods'] != 0:
            raise ValueError(row)
        hashes = {}
        for field in ('ids', 'flags', 'discrete', 'values'):
            path = out / (field + '.bin')
            ref = expected[field][order]
            actual = np.fromfile(path, ref.dtype).reshape(ref.shape)
            if field == 'values':
                np.testing.assert_allclose(actual, ref, rtol=1e-10, atol=1e-6, equal_nan=False)
                np.testing.assert_array_equal(actual[ref == 0], 0.)
            else:
                np.testing.assert_array_equal(actual, ref)
            hashes[field] = digest(path)
        print(json.dumps(dict(book=name, hashes=hashes, status='pass', diagnostic_wall_s=seconds,
                              peak_kib=usage.ru_maxrss, **row)), flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        run(Path(sys.argv[1]).resolve(), Path(work))
