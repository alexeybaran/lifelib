"""Reproduce the public counterfactual books. Do not copy reference vectors."""
import os
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PLATFORM = HERE.parents[1]
sys.path.insert(0, str(PLATFORM / 'authoring-trial'))
import fixtures
import holdouts

BOOKS = Path(os.environ.get("POC4_BOOKS", "/workspace/poc4-books"))
OUT = Path(os.environ.get("POC4_OUT", "/workspace/poc4-out"))
GOLD = Path(os.environ.get("POC4_GOLD", "/workspace/poc4-gold"))
VA = PLATFORM / 'round2/va-inputs'


def build():
    BOOKS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        fixtures.books(work)
        h2 = holdouts.book(work, VA)
        for width, src in [('3', work/'3/book'), ('4', work/'4/book'), ('h2', h2)]:
            dest = BOOKS / width
            dest.mkdir(exist_ok=True)
            shutil.copytree(src/'data', dest/'data', dirs_exist_ok=True)
            for name in ['formulas', 'refs', 'data', 'results']:
                shutil.copy(src/(name+'.json'), dest)


if __name__ == '__main__':
    build()
