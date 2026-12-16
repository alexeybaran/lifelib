"""Supply the missing ULSG class_count using the toolkit's own Data.class_count convention."""
import csv
import json
import math
from pathlib import Path
import shutil
import sys

kit = Path(sys.argv[1])
table = kit / 'pilot-package/models/guaranteed_ul/class_factor_table.csv'
with table.open() as src:
    rows = list(csv.DictReader(src))
labels = {r['rate_class'].strip() for r in rows}
if '' in labels or len(labels) != len(rows) or not all(0 <= float(r['factor']) < math.inf for r in rows):
    raise ValueError(table)
book = Path('../round2/unseen-inputs')
dest = Path('build/ulsg-inputs')
shutil.copytree(book, dest)
metadata = dest / 'data.json'
schema = json.loads(metadata.read_text())
if 'class_count' in schema:
    raise ValueError('input ABI changed')
schema['class_count'] = {'kind':'scalar', 'value':len(rows)}
metadata.write_text(json.dumps(schema))
