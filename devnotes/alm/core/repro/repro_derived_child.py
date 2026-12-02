"""Platform gap (modelx, live): a Space derived from a child Space of an ItemSpace's parent
does not get the base's own child Spaces, and a relative Reference to the parent's static
Space set on the base resolves to the static Space (not the item) in the derived Space's items.

    Path[s] (formula: s)            Run[r] child of Path, Run.P = Path (relative), Run.Dec child of Run
    Trial = Path.new_space('Trial', bases=Path.Run, formula=lambda b: None)

Observed: 'Dec' not in Trial.spaces; Path[0].Trial[1].P is the static Path, while
Path[0].Run[1].P is Path[0].  Expected (as for Run): both like Run's.
usage: python repro_derived_child.py"""
import modelx as mx

m = mx.new_model('ReproDerived')
path = m.new_space('Path', formula=lambda s: None)
run = path.new_space('Run', formula=lambda r: None)
run.P = path
run.new_cells('where', lambda: P)
dec = run.new_space('Dec', formula=lambda dm: None)
dec.new_cells('x', lambda: dm * 2)
trial = path.new_space('Trial', bases=run, formula=lambda b: None)
print('Run.spaces:', list(run.spaces), ' Trial.spaces:', list(trial.spaces))
print('Run item  P ->', m.Path[0].Run[1].where())
print('Trial item P ->', m.Path[0].Trial[1].where())
m.close()
