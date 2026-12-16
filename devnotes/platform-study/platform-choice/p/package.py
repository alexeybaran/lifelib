"""Relocate the P preview worker and dynamic runtime. No namespace claim."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package(home, root):
    binary = home / 'screen/P/myga-transfer/cpu/artifacts/pilot'
    stage = root / 'build'
    stage.mkdir()
    shutil.copy(binary, stage)
    for entry in subprocess.check_output(['ldd', binary], text=True).split():
        if entry.startswith('/'):
            shutil.copy(entry, stage)
    manifest = {f.name: dict(bytes=f.stat().st_size, sha256=digest(f)) for f in stage.iterdir()}
    stage.rename(root / 'relocated')
    runtime = root / 'relocated'
    print(json.dumps(dict(manifest=manifest, total_bytes=sum(f['bytes'] for f in manifest.values()))))
    source = Path(__file__).resolve().parents[2] / 'round2/myga-inputs'
    expected = np.load(home / 'gold/myga-transfer.npz')
    size = len(expected['ids'])
    for name, order in [('shipped', np.arange(size)), ('reversed', np.arange(size)[::-1])]:
        book, dest = root / name, root / (name+'-out')
        shutil.copytree(source / 'data', book / 'data')
        shutil.copy(source / 'data.json', book)
        dest.mkdir()
        for k, spec in json.loads((source / 'data.json').read_text()).items():
            if spec.get('shape', [0])[0] == size:
                path = book / 'data' / (k+'.bin')
                data = np.fromfile(path, spec['dtype']).reshape(spec['shape'], order='F')
                data[order].ravel(order='F').tofile(path)
        isolated = '--isolate' in sys.argv
        command = []
        if isolated:
            command = ['bwrap', '--unshare-all', '--die-with-parent', '--clearenv',
                       '--ro-bind', runtime, '/worker', '--ro-bind', book, '/book',
                       '--bind', dest, '/out', '--chdir', '/worker', '--dev', '/dev',
                       '--setenv', 'PILOT_DATA', '/book', '--setenv', 'PILOT_REPS', '1',
                       '--setenv', 'OMP_NUM_THREADS', '1']
        process = subprocess.run(command + [
            './ld-linux-x86-64.so.2', '--inhibit-cache', '--library-path', '.', './pilot',
            'loop-run', 'shipped', '1', '/out' if isolated else dest], cwd=runtime, text=True,
            env=dict(PILOT_DATA=str(book), PILOT_REPS='1', OMP_NUM_THREADS='1'), capture_output=True)
        if process.returncode:
            raise ValueError(process.stdout, process.stderr)
        result = json.loads(process.stdout)
        if not result['ok'] or result['errors']['flags'] or result['precision'] != 'f64':
            raise ValueError(result)
        hashes = {}
        for file, field in [('policy', 'ids'), ('discrete_shipped', 'discrete'), ('myga_results', 'values')]:
            path = dest / (file+'.bin')
            ref = expected[field][order]
            actual = np.fromfile(path, ref.dtype).reshape(ref.shape)
            if field == 'values':
                np.testing.assert_allclose(actual, ref, rtol=1e-10, atol=1e-6, equal_nan=False)
                np.testing.assert_array_equal(actual[ref == 0], 0.)
            else:
                np.testing.assert_array_equal(actual, ref)
            hashes[field] = digest(path)
        print(json.dumps(dict(book=name, isolated=isolated, hashes=hashes, status=result)))


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        package(Path(sys.argv[1]), Path(work))
