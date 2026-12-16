"""Check bwrap stages externally against independently validated screen receipts."""
import hashlib
import json
from pathlib import Path
import re
import sys


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


root, home = map(Path, sys.argv[1:])
manifest = root / 'inputs.sha256'
for case in ('M-forward', 'M-reverse', 'myga-base', 'myga-transfer'):
    for mode in ('recursive', 'cpu'):
        work, = root.glob(f'{case}-{mode}.*')
        screen = home / 'screen/P' / case / mode
        log = work / 'access.log'
        access = log.read_text()
        sources = sorted(set(re.findall(r'openat\(AT_FDCWD, "/src/([^"]+)", .*?\) += \d+', access)))
        launches = re.findall(r'execve\("([^"]+)".*?\) += 0', access)
        if not launches or not sources:
            raise ValueError('empty audit')
        files = ['report/' + k + '.bin' for k in ('values', 'ids', 'flags', 'discrete')]
        files += ['artifacts/effective.json', 'artifacts/edit.diff']
        if mode == 'cpu':
            files += ['artifacts/model.h', 'artifacts/myga.json']
            result = json.loads((work / 'artifacts/status.json').read_text())
            if not result['ok'] or result['errors']['flags']:
                raise ValueError(result)
        hashes = {k: digest(work / k) for k in files}
        for path, actual in hashes.items():
            if actual != digest(screen / path):
                raise ValueError((case, mode, path))
        if mode == 'cpu':
            hashes['artifacts/pilot'] = digest(work / 'artifacts/pilot')
        print(json.dumps(dict(case=case, mode=mode, screen_match=files, hashes=hashes,
                              manifest=digest(manifest), access=digest(log), opened=sources,
                              launched=launches)), flush=True)
