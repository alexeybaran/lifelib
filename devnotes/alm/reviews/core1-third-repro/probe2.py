from common import *
print('n_g2', m.Scenarios.n_g2, 'stress_id', m.Scenarios.stress_id)
print('views', list(m.Scenarios.views.keys()) if hasattr(m.Scenarios.views,'keys') else m.Scenarios.views)
print(F.FWD)
