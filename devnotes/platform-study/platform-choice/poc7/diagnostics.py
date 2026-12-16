"""Static inspection only. Counts cannot attribute elapsed time."""
import json
from pathlib import Path
import sys

from trial import write_csv, screen


def inspect(root):
    results=[]
    for artifact in sorted((root/'screen/C').glob('*/cpu/artifacts')):
        if not (artifact.parent/'status').exists():
            continue
        generated=artifact/'Generated.cs'
        source=generated.read_text()
        plan=json.loads((artifact/'plan.json').read_text())
        results.append(dict(case=artifact.parents[1].name,sha256=screen.verify.digest(generated),
                            instances=len(plan['order']),catch_sites=source.count('catch (Exception'),
                            deferred_reads=source.count('deferredFailure ??='),
                            generated_bytes=generated.stat().st_size))
    if results:
        write_csv(root/'cs-structure.csv',results)


if __name__=='__main__':
    inspect(Path(sys.argv[1]))
