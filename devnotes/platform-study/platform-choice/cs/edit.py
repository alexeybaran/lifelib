"""Produce full authored model revisions, never patch emitted code."""
from pathlib import Path
import sys

case, source = sys.argv[1:]
model = Path(source).read_text()


def change(old, new):
    global model
    if model.count(old) != 1:
        raise ValueError(f'Nonunique source anchor {old}')
    model = model.replace(old, new)


if case in ('M-forward', 'M-cycle'):
    change('return Assumptions.CommRateAcq * Premiums(month);',
           'return Assumptions.CommRateAcq * Premiums(month) + 0.01 * Expenses(month);')
if case in ('M-reverse', 'M-cycle', 'U1'):
    term = ('(month >= 4 ? 0.015625 * Commissions(month - 3) : 0.0)'
            if case == 'U1' else '0.01 * Commissions(month)')
    change('return acquisition + maintenance * PolsIf(month);',
           f'return acquisition + maintenance * PolsIf(month) + {term};')
if case == 'V-upstream':
    change('return PremiumPp(month) * PolsIf(month);',
           'return PremiumPp(month) * PolsIf(month) * 1.01;')
if case in ('V-start', 'V-invalid'):
    start = 3 if case == 'V-start' else 1
    change('month >= 2 ? FeeByAmount', f'month >= {start} ? FeeByAmount')
if case == "U2":
    change("FeeByAmount(double x) => 0.02 * x;",
           "FeeByAmount(double x) => 0.01375 * x + (x > 0 ? 0.625 : 0.0);")
print(model, end='')
