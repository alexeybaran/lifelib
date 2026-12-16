"""Verify direct and adapted original Julia outputs after the toolkit driver."""
from pathlib import Path
import hashlib
import json
import sys

base = Path(sys.argv[1])
for model, task in [('myga','myga'),('va','va'),('ulsg','unseen')]:
    folder = Path('build/ulsg-fix') if model == 'ulsg' else base / 'pilot-recursive/julia' / model / 'shipped/1'
    expected = Path('../round2') / (task+'-inputs/results_shipped.bin')
    actual = folder / (task+'_results.bin')
    if not expected.stat().st_size or actual.read_bytes() != expected.read_bytes():
        raise ValueError(actual)
    print(json.dumps(dict(model=model, bytes=actual.stat().st_size,
                          sha256=hashlib.sha256(actual.read_bytes()).hexdigest(),
                          bit_equal=True, class_count_added=model=='ulsg')))
