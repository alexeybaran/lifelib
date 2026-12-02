"""Part B: a relative Reference to the parent's Space inside Path[k].Trial[b]."""
import modelx as mx

def build():
    m = mx.new_model()
    Path = m.new_space('Path', formula="lambda k: {'refs': {'scale': 10 * k}}",
                       refs={'scale': 1})
    Path.new_cells('rate', 'lambda: scale')           # reads a Reference only
    Path.new_cells('inp', 'lambda: 0')                 # an input on the static Space
    Path.inp[()] = 5
    Other = Path.new_space('Other')
    Other.new_cells('c', 'lambda: 3')
    Trial = Path.new_space('Trial', formula='lambda b: None', refs={'P': Path, 'O': Other, 'R': Path.rate})
    Trial.new_cells('via_ref', 'lambda: P.rate()')
    Trial.new_cells('via_input', 'lambda: P.inp()')
    Trial.new_cells('via_cells_ref', 'lambda: R()')
    Trial.new_cells('via_other', 'lambda: O.c()')
    Trial.new_cells('neighbour', 'lambda: P[2].rate()')     # static Path's items
    Trial.new_cells('sibling_trial', 'lambda: P.Trial[b + 1].via_ref()')
    return m

m = build()
m.Path[1].inp[()] = 7      # input on the Direct item
for name in ('via_ref', 'via_input', 'via_cells_ref', 'via_other', 'neighbour', 'sibling_trial'):
    try:
        v = getattr(m.Path[1].Trial[0], name)()
    except Exception as e:
        v = 'raises %s: %s' % (type(e).__name__, str(e).splitlines()[1][:90] if '\n' in str(e) else str(e)[:90])
    try:
        w = getattr(m.Path[1].Trial, name)()
    except Exception as e:
        w = 'raises %s' % type(e).__name__
    print('%-14s Path[1].Trial[0]: %-40s  Path[1].Trial: %s' % (name, v, w))
