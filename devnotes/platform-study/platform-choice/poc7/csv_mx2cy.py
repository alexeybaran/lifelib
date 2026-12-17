"""Bind the compiled editable Data space to the requested product CSV directory."""
import hashlib
import json
import os
from pathlib import Path
import sys


def identity(product):
    from csv_inputs import product_dir
    directory = product_dir(product)
    tables = {file.name: hashlib.sha256(file.read_bytes()).hexdigest()
              for file in sorted(directory.glob('*.csv'))}
    if 'model_point_table_sec.csv' not in tables:
        raise FileNotFoundError(directory/'model_point_table_sec.csv')
    return dict(loader=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), tables=tables)


def main(key, inputs, out, book, threads):
    work = Path(os.environ['PILOT_WORK'])
    sys.path.insert(0, str(work/'pilot/incumbent/src'))
    import sec_models
    import myga
    source = (Path(os.environ['POC7_CSV_ROOT']) / sec_models.MODELS[key][0]).resolve(strict=True)
    # The stock driver uses the build folder for both code and CSV discovery.
    # Preserve its original cyclic expansion and partitioning, passing it a
    # source directory only for reading data. Extensions stay in the build.
    book_dir = myga.book_dir

    def csv_book(label, scratch, points, build):
        return book_dir(label, scratch, points, source)

    myga.book_dir = csv_book
    sec_models.run(key, inputs, out, book, threads)


if __name__ == '__main__':
    main(*sys.argv[1:])
