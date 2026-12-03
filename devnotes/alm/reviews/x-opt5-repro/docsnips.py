import sys, os, tempfile, traceback
sys.path.insert(0, os.environ['X5'])
from cookbook import keyrate, data
from almopt.pulp import *
import almopt
b = data.bonds(); q = data.book(b); prob = keyrate.mandate(b, q, data.liabilities(b, q))
checks = []
def chk(label, f):
    try:
        r = f(); checks.append((label, 'OK', repr(r)[:90]))
    except Exception as e:
        checks.append((label, 'FAIL', f'{type(e).__name__}: {e}'[:120]))
st = prob.solve()
buy = prob.blocks['buy'].expr
chk('stats.status == LpSolveStatus.Optimal', lambda: st.status == LpSolveStatus.Optimal)
chk('stats.objective', lambda: st.objective)
chk('prob.objective.value()', lambda: prob.objective.value())
chk('value(buy) array', lambda: value(buy))
chk("buy[3].value()", lambda: buy[3].value())
chk("get_constraint_by_name('turnover').pi", lambda: prob.get_constraint_by_name('turnover').pi)
chk("get_constraint_by_name('turnover').slack", lambda: prob.get_constraint_by_name('turnover').slack)
chk("get_constraint_by_name('issuer').pi (array)", lambda: prob.get_constraint_by_name('issuer').pi)
chk("issuer .labels", lambda: prob.get_constraint_by_name('issuer').labels)
lab = prob.get_constraint_by_name('issuer').labels[0]
chk(f"issuer['{lab}'].pi", lambda: prob.get_constraint_by_name('issuer')[lab].pi)
chk("prob.constraints()", lambda: [c.name for c in prob.constraints()])
chk("prob.constraints['turnover'] (classic)", lambda: prob.constraints['turnover'].pi)
chk("prob.solution.binding()", lambda: prob.solution.binding()[:2])
chk("prob.solution.soft_use()", lambda: prob.solution.soft_use()[:2])
chk("prob.show('issuer')", lambda: prob.show('issuer')[:60])
chk("prob.check({'buy': x})", lambda: prob.check({'buy': value(buy)}))
chk("prob.numVariables(), numConstraints()", lambda: (prob.numVariables(), prob.numConstraints()))
chk("prob.variables()[0].name", lambda: prob.variables()[0].name)
chk("prob.writeLP", lambda: prob.writeLP(os.path.join(tempfile.mkdtemp(), 'k.lp')) and 'written')
chk("prob.writeMPS", lambda: prob.writeMPS(os.path.join(tempfile.mkdtemp(), 'k.mps')) and 'written')
chk("buy.dj via buy[0].dj", lambda: buy[0].dj)
chk("x.round / unfixValue / isFixed (PuLP 4 names)", lambda: [hasattr(buy[0], n) for n in ('round', 'unfixValue', 'isFixed')])
chk("LpConstraint.set_coefficient (PuLP 4)", lambda: hasattr(LpConstraint, 'set_coefficient'))
chk("prob.copy / deepcopy (PuLP)", lambda: [hasattr(prob, n) for n in ('copy', 'deepcopy', 'toDict', 'sequentialSolve', 'add_column', 'remove_variables', 'fixObjective')])
for c in checks: print(f'{c[1]:4} {c[0]:48} {c[2]}')
