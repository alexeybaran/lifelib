"""Model-only revisions applied to complete C# source before Roslyn binding."""
from pathlib import Path
import sys

case, source = sys.argv[1:]
model = Path(source).read_text()


def change(old, new):
    global model
    if model.count(old) != 1:
        raise ValueError(f'nonunique source anchor {old}')
    model = model.replace(old, new)


if case.startswith('V-elif'):
    change('throw new ArgumentException("outside fee domain");',
           'throw new ArgumentException("outside fee domain"); else')
elif case.startswith(('V-guard-year','V-current-fee','S-fee')):
    anchor = 'return (acq + per_contract + per_av) * PolsIf(month)'
    helper = ''
    term = '(IsWdYear(month) ? 1.0 : 0.0)'
    if case.startswith('V-guard'):
        helper = '''private double ActivityFee(long month) {
        if (!IsAnniv(month) || PolicyYear(month) == 1)
            return IsWdYear(month) ? 1.0 : 0.0;
        return 0.0;
    }'''
        term = 'ActivityFee(month)'
    if case.startswith('S-'):
        anchor = 'Assumptions.ExpenseClaim * PolsDeath(month)'
        helper = 'private double GraceFee(long month) => GraceMth(month) > 0 ? PolsIf(month) / 8.0 : 0.0;'
        term = 'GraceFee(month)'
    change(anchor, anchor+' + '+term)
    if helper:
        change('[Cell("expenses")]', helper+'\n    [Cell("expenses")]')
elif case not in ('S-alt','S-grace','S-tax','S-restore'):
    raise ValueError(case)
print(model, end='')
