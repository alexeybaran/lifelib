"""Verify two books with the same Julia report function and fresh policy state."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / 'end-to-end-trial/eval'))
from check import validate, require, e
from reference import fingerprint

CALL = 'Base.invokelatest(verify, f, make_policy(), months, count, length(continuous), length(discrete), dest)'
SECOND = '''
        mode == "recursive" || error("this probe requires fresh recursive policy state")
        cp(dest * "-input", "data"; force=true)
        data2, assumptions2 = loadbook(m, overrides)
        fresh = NativeCells.Policy(data2, assumptions2, 0, m.SCALAR_COUNTS, m.INDEXED_COUNTS, months)
        Base.invokelatest(verify, f, fresh, months, count, length(continuous), length(discrete), dest * "-alternate")
'''


def verify(home, work, family):
    key = f'regression-{family}-2'
    subprocess.run(['bash', ROOT / 'jl/stage.sh', work], check=True)
    stage = work / 'native-performance-recovery/jl'
    main = stage / 'main.jl'
    code = main.read_text()
    require(code.count(CALL) == 1, 'driver drift')
    main.write_text(code.replace(CALL, CALL + SECOND))
    changed = home / 'books' / (family + '-alternate')
    shutil.copytree(changed / 'data', work / (key + '-input'))
    art = work / 'artifacts'
    env = dict(os.environ, POC5_JULIA_ARTIFACTS=str(art), POC5_JULIA_SCRATCH=str(work))
    env.pop('POC5_JULIA_EDIT', None)
    subprocess.run(['bash', stage / 'replay.sh', 'verify', key, 'recursive', work / key],
                   env=env, stdout=sys.stderr, check=True)
    for name, book in [(key, ROOT.parent / 'round2/va-inputs'), (key + '-alternate', changed)]:
        row = validate(work / name, name, home / 'gold')
        require(row['input'] == fingerprint(book), 'book mismatch')
        row.pop('checked_s')
        row.update(case=name, route='J', mode='recursive', driver=e.digest(main),
                   artifact=(art / 'artifact.sha256').read_text().strip(),
                   revision=e.digest(art / 'revision.jl'), report=e.digest(art / 'report.jl'))
        print(json.dumps(row, sort_keys=True), flush=True)


if __name__ == '__main__':
    for family in sys.argv[2:] or ['threshold', 'annual']:
        require(family in ('threshold', 'annual'), 'unknown family')
        with tempfile.TemporaryDirectory() as tmp:
            verify(Path(sys.argv[1]).resolve(), Path(tmp), family)
