from LiabBlock_nomx import mx_model as m
s = m.Liab
for t in range(25):
    s.rates[t] = 0.002 + 0.0001 * t
    s.net_cf(t)
    s.reserve(t)
