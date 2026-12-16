"""Stage VA position books through the original P6 source and report boundary."""
import os
from pathlib import Path
import sys

import run

case,mode,dest=sys.argv[1:]
revision,width=case.rsplit('-',1)
stage=run.e.stage
book=Path(os.environ['POC5_BOOKS'])/('h2' if case == 'h2-3' else width)


def prepare(root,product,version):
    cfg,shipped,schema=stage(root,product,version)
    if width=='2':
        return cfg,shipped,schema
    for name in ('refs.json','data.json','formulas.json'):
        if (shipped/name).read_bytes()!=(book/name).read_bytes():
            raise ValueError(f'book changed {name}')
    return cfg,book,run.e.read(book/'results.json')


run.e.stage=prepare
run.run(revision+'-2',mode,Path(dest).resolve())
