"""Part B: a sibling whose name starts with the item's Space name (Trial / Trial2)."""
import modelx as mx
m = mx.new_model()
Path = m.new_space('Path', formula="lambda k: {'refs': {'scale': 10 * k}}", refs={'scale': 1})
T2 = Path.new_space('Trial2'); T2.new_cells('c', 'lambda: 100 + k')
Ot = Path.new_space('Other'); Ot.new_cells('c', 'lambda: 100 + k')
Trial = Path.new_space('Trial', formula='lambda b: None', refs={'T2': T2, 'O': Ot})
Trial.new_cells('via_t2', 'lambda: T2.c()')
Trial.new_cells('via_other', 'lambda: O.c()')
for n in ('via_other', 'via_t2'):
    for label, sp in (('Path[1].Trial', lambda: m.Path[1].Trial), ('Path[1].Trial[0]', lambda: m.Path[1].Trial[0])):
        try:
            print(n, label, getattr(sp(), n)())
        except Exception as e:
            print(n, label, 'raises', type(e).__name__, str(e).strip().splitlines()[-1][:120])
