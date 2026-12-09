"""Block Run: the month loop in one Cell (A2s) and on-demand views; reads book(), rates(),
liab_cf(), strategy(), outputs() from the other blocks.  References: core, between (the
between-decision policies, plain functions, in order), floor, months."""
import stubcore

REFS = dict(core=stubcore, between=[stubcore.prorata_funding], floor=0.01, months=stubcore.MONTHS)


def result():
    return core.run(book(), rates(), liab_cf(), policies(), strategy(), months)[0]


def state(t):
    return core.run(book(), rates(), liab_cf(), policies(), strategy(), months, stop=t)[1]


def month(t):
    return core.month(book(), rates(), liab_cf(), policies(), strategy(), t)


def policies():
    return core.Policies(list(between), outputs(), floor)
