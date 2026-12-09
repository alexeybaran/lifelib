"""Input directories for S0a runs: usage make_inputs.py ROOT.
ROOT/{shipped,twins}_{p60,k12}: the shipped book (14 points) or its 7 twins, with
shock_steps.csv either one tenor (60: one key with weight 1 at every tenor, a parallel 1 bp
shift) or the shipped twelve tenors."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_cfg import prepare_book  # noqa: E402

root = Path(sys.argv[1])
for book in ('shipped', 'twins'):
    for name, shocks in (('p60', '60'), ('k12', '')):
        folder = root / f'{book}_{name}'
        folder.mkdir(parents=True, exist_ok=True)
        prepare_book(folder, book, shocks)
        print(folder)
