"""Export the small block and whole models that mx2cy compiles (20 model points; ranges are
declared to 2,000 model points and 600 months in spec_pc2.py, inputs bound at load).
  python export_small.py DIR"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import modelx as mx
import model

d = Path(sys.argv[1])
for name, build in (('LiabBlock', model.build_block), ('Whole', model.build_whole)):
    m = build(name, n_mp=20)
    mx.export_model(m, d / (name + '_nomx'))
    m.close()
