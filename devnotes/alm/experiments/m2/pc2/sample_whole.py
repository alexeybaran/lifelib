from Whole_nomx import mx_model as m
for t in range(25):
    m.Asset.asset(t)
    m.Liab.reserve(t)
