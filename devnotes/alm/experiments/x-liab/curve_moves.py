"""One-year moves of the annual-effective zero curve on the G2++ paths, at the key tenors.

    python curve_moves.py --build DIR --paths 50 --out results/curve_moves.json

z(v, tau) = P(v+1, v+1+tau)^(-12/tau) - 1 on path s (the curve a close v observes: Market's
base curve); a move is z(v+12, tau) - z(v, tau) for closes v = -1, 11, ..., 479.  Tenors: the
union of the 12- and 5-key tenors."""
import argparse, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import load  # noqa: E402
from xliab.model import K12, K5, CLOSES  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument('--build'); p.add_argument('--paths', type=int, default=50); p.add_argument('--out')
a = p.parse_args()
m = load(a.build)
E = m.ESG
tenors = sorted(set(K12) | set(K5))
z = {}
for s in range(1, a.paths + 1):
    for v in CLOSES:
        z[s, v] = [E.P_t_T_path(v + 1, v + 1 + t, s) ** (-12.0 / t) - 1.0 for t in tenors]
moves = [[z[s, v + 12][k] - z[s, v][k] for k in range(len(tenors))]
         for s in range(1, a.paths + 1) for v in CLOSES[:-1]]
levels = {f'{s},{v}': z[s, v] for (s, v) in z}
Path(a.out).write_text(json.dumps({'tenors': tenors, 'moves': moves, 'levels_path1':
                                   {v: z[1, v] for v in CLOSES}}))
print(len(moves), 'moves at tenors', tenors)
