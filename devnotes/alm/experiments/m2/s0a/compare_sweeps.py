"""Compare two sweep.py outputs on the item-Cells present in both (the kept ones).
usage: compare_sweeps.py REF.json OTHER.json [--allow-missing]
Prints counts and every differing item-Cell; exit status 1 if any differ."""
import json
import sys

ref = json.load(open(sys.argv[1]))['cells']
other = json.load(open(sys.argv[2]))['cells']
common = sorted(set(ref) & set(other))
only_ref = sorted(set(ref) - set(other))
only_other = sorted(set(other) - set(ref))
values = sum(ref[k].get('n', 0) for k in common)
skipped = [k for k in common if 'skipped' in ref[k]]
diff = [k for k in common if ref[k] != other[k]]
cells = sorted({k.split('.', 1)[1] for k in common})
print(f'item-cells: common {len(common)} ({values} values, {len(cells)} distinct Cells), '
      f'only in ref {len(only_ref)}, only in other {len(only_other)}, skipped {len(skipped)}, '
      f'differ {len(diff)}')
if only_other:
    print('only in other:', only_other[:20])
for k in diff[:50]:
    print('DIFF', k, ref[k], other[k])
sys.exit(1 if diff else 0)
