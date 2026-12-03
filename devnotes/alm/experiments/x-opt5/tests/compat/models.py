"""Mandates written once in PuLP's classic syntax and run unchanged by real PuLP (3.x) and by
almopt.pulp: each function takes the module ``pl`` (``import pulp as pl`` or ``import
almopt.pulp as pl``: the import switch) and returns ``(prob, collections)``, where
``collections`` maps a name to the variables to compare ({key: LpVariable} or one variable).

Only PuLP's own vocabulary is used here -- LpProblem, LpVariable(.dicts), lpSum, lpDot,
prob +=, LpConstraint.makeElasticSubProblem / prob.extend, cat=LpInteger -- written element by
element, as a PuLP user writes it."""
import numpy as np


def whiskas(pl):
    """PuLP's own case study (the Whiskas cat food blend), with named constraints."""
    ing = ['CHICKEN', 'BEEF', 'MUTTON', 'RICE', 'WHEAT', 'GEL']
    costs = dict(zip(ing, [0.013, 0.008, 0.010, 0.002, 0.005, 0.001]))
    protein = dict(zip(ing, [0.100, 0.200, 0.150, 0.000, 0.040, 0.000]))
    fat = dict(zip(ing, [0.080, 0.100, 0.110, 0.010, 0.010, 0.000]))
    fibre = dict(zip(ing, [0.001, 0.005, 0.003, 0.100, 0.150, 0.000]))
    salt = dict(zip(ing, [0.002, 0.005, 0.007, 0.002, 0.008, 0.000]))
    prob = pl.LpProblem('The_Whiskas_Problem', pl.LpMinimize)
    x = pl.LpVariable.dicts('Ingr', ing, 0)
    prob += pl.lpSum([costs[i] * x[i] for i in ing]), 'Total Cost of Ingredients per can'
    prob += pl.lpSum([x[i] for i in ing]) == 100, 'PercentagesSum'
    prob += pl.lpSum([protein[i] * x[i] for i in ing]) >= 8.0, 'ProteinRequirement'
    prob += pl.lpSum([fat[i] * x[i] for i in ing]) >= 6.0, 'FatRequirement'
    prob += pl.lpSum([fibre[i] * x[i] for i in ing]) <= 2.0, 'FibreRequirement'
    prob += pl.lpSum([salt[i] * x[i] for i in ing]) <= 0.4, 'SaltRequirement'
    return prob, dict(x=x)


def transport(pl):
    """PuLP's beer distribution case study: routes as tuple keys, supply and demand rows."""
    wh = ['A', 'B']
    supply = {'A': 1000, 'B': 4000}
    bars = ['1', '2', '3', '4', '5']
    demand = {'1': 500, '2': 900, '3': 1800, '4': 200, '5': 700}
    costs = [[2, 4, 5, 2, 1], [3, 1, 3, 2, 3]]
    cost = {w: {b: costs[i][j] for j, b in enumerate(bars)} for i, w in enumerate(wh)}
    routes = [(w, b) for w in wh for b in bars]
    prob = pl.LpProblem('Beer_Distribution_Problem', pl.LpMinimize)
    v = pl.LpVariable.dicts('Route', (wh, bars), 0, None, pl.LpContinuous)
    prob += pl.lpSum([v[w][b] * cost[w][b] for (w, b) in routes]), 'Sum_of_Transporting_Costs'
    for w in wh:
        prob += pl.lpSum([v[w][b] for b in bars]) <= supply[w], f'Sum_of_Products_out_of_{w}'
    for b in bars:
        prob += pl.lpSum([v[w][b] for w in wh]) >= demand[b], f'Sum_of_Products_into_Bar{b}'
    return prob, dict(route={f'{w}{b}': v[w][b] for w, b in routes})


def keyrate(pl, b=None, q=None, liab=None):
    """Cookbook mandate (i) element by element: cash by currency, key-rate match softened by
    bounded under/over variables, issuer caps, turnover; maximise carry."""
    from cookbook import data
    b = b or data.bonds()
    q = data.book(b) if q is None else q
    liab = liab or data.liabilities(b, q)
    n, K = b.n, range(5)
    prob = pl.LpProblem('key_rates', pl.LpMaximize)
    buy = pl.LpVariable.dicts('buy', range(n), lowBound=0)
    sell = pl.LpVariable.dicts('sell', range(n), lowBound=0)
    for i in range(n):
        sell[i].upBound = float(q[i])
    cash = pl.LpVariable.dicts('cash', range(2), lowBound=0)
    under = pl.LpVariable.dicts('under', K, lowBound=0)
    over = pl.LpVariable.dicts('over', K, lowBound=0)
    for j in K:
        under[j].upBound = over[j].upBound = float(0.1 * liab.kr[j])
    post = [float(q[i]) + buy[i] - sell[i] for i in range(n)]
    total = float(q @ b.price) + 100.0
    for c in range(2):
        rows = [i for i in range(n) if b.ccy[i] == c]
        prob += (cash[c] == 50.0 - pl.lpSum((b.price[i] + b.cost[i]) * buy[i] for i in rows)
                 + pl.lpSum((b.price[i] - b.cost[i]) * sell[i] for i in rows)), f'cash_{c}'
    for j in K:
        prob += (pl.lpSum(b.kr[i, j] * post[i] for i in range(n)) + under[j] - over[j]
                 == liab.kr[j]), f'kr_{j}'
    for k in np.unique(b.issuer):
        prob += (pl.lpSum(b.price[i] * post[i] for i in range(n) if b.issuer[i] == k)
                 <= 0.25 * total), f'issuer_{k}'
    prob += pl.lpSum(b.price[i] * (buy[i] + sell[i]) for i in range(n)) <= 0.5 * total, \
        'turnover'
    prob += (pl.lpDot(list(b.carry), post) - pl.lpSum(under.values())
             - pl.lpSum(over.values())), 'carry'
    return prob, dict(cash=cash)


def cashflow(pl):
    """Cookbook mandate (ii) element by element: a five-year ladder with cash carried over."""
    from cookbook import data
    b, liab = data.bonds(), data.liabilities()
    prob = pl.LpProblem('cashflow', pl.LpMaximize)
    x = pl.LpVariable.dicts('buy', range(b.n), lowBound=0)
    cash = pl.LpVariable.dicts('cash', range(5), lowBound=0)
    prob += pl.lpDot(list(b.price), [x[i] for i in range(b.n)]) <= 2500.0, 'budget'
    for t in range(5):
        carry_in = 1.02 * cash[t - 1] if t else 0
        prob += (pl.lpSum(b.cf[i, t] * x[i] for i in range(b.n)) + carry_in - cash[t]
                 == liab.outflows[t]), f'ladder_{t}'
    prob += cash[4] + 0.1 * pl.lpSum(b.carry[i] * x[i] for i in range(b.n))
    return prob, dict(cash=cash)


def credit(pl):
    """Cookbook mandate (v) element by element: issuer caps exempting governments, rating
    and cell caps, a per-bond BBB cap, an average-rating ratio written linearly."""
    from cookbook import data
    b = data.bonds(20)
    score = np.array([1.0, 2.0, 3.0, 4.0])[b.rating]
    I = range(b.n)
    prob = pl.LpProblem('credit', pl.LpMaximize)
    x = pl.LpVariable.dicts('buy', I, lowBound=0)
    value = {i: b.price[i] * x[i] for i in I}
    prob += pl.lpSum(value.values()) == 1000.0, 'budget'
    prob += pl.lpSum(value[i] for i in I if b.rating[i] == 3) <= 200.0, 'bbb'
    for k in sorted(set(b.issuer[b.sector != 0])):
        prob += pl.lpSum(value[i] for i in I if b.issuer[i] == k and b.sector[i] != 0) \
            <= 150.0, f'issuer_{k}'
    for s in (1, 2):
        for r in range(4):
            rows = [i for i in I if b.sector[i] == s and b.rating[i] == r]
            if rows:
                prob += pl.lpSum(value[i] for i in rows) <= 100.0, f'cell_{s}_{r}'
    for i in I:
        if b.rating[i] == 3:
            prob += value[i] <= 50.0, f'bbb_name_{i}'
    prob += pl.lpSum((score[i] - 2.5) * value[i] for i in I) <= 0, 'avg_rating'
    prob += pl.lpSum(b.carry[i] * x[i] for i in I)
    return prob, dict(x=x)


def knapsack(pl):
    """Integer and binary variables (cat=): almopt passes integrality to HiGHS."""
    w = [12, 7, 11, 8, 9]
    v = [24, 13, 23, 15, 16]
    prob = pl.LpProblem('knapsack', pl.LpMaximize)
    take = pl.LpVariable.dicts('take', range(5), cat=pl.LpBinary)
    extra = pl.LpVariable('extra', 0, 3, pl.LpInteger)
    prob += pl.lpSum(v[i] * take[i] for i in range(5)) + 2 * extra
    prob += pl.lpSum(w[i] * take[i] for i in range(5)) + 5 * extra <= 26, 'capacity'
    return prob, dict(take=take, extra=extra)


def elastic(pl):
    """PuLP's elastic constraint: a demand that may be missed at a penalty, the first 10%
    free."""
    prob = pl.LpProblem('elastic', pl.LpMinimize)
    x = pl.LpVariable('x', 0, 60)
    y = pl.LpVariable('y', 0, 30)
    prob += 2 * x + 3 * y, 'cost'
    prob += x + y >= 50, 'capacity'
    c = pl.LpConstraint(e=x + 2 * y, sense=pl.LpConstraintGE, name='demand', rhs=100)
    prob.extend(c.makeElasticSubProblem(penalty=1.5, proportionFreeBound=0.1))
    return prob, dict(x=x, y=y)


def infeasible(pl):
    prob = pl.LpProblem('infeasible', pl.LpMinimize)
    x = pl.LpVariable('x', 0, 10)
    prob += x
    prob += x >= 20, 'too_much'
    return prob, dict(x=x)


def unbounded(pl):
    prob = pl.LpProblem('unbounded', pl.LpMaximize)
    x = pl.LpVariable('x', 0)
    y = pl.LpVariable('y', 0, 4)
    prob += x + y
    prob += x - y >= 1, 'link'
    return prob, dict(y=y)


def free_and_equality(pl):
    """Free variables (PuLP's default bounds), equality rows, a constant in the objective and
    a range written as two rows."""
    prob = pl.LpProblem('free', pl.LpMinimize)
    a = pl.LpVariable.dicts('a', ['p', 'q', 'r'])
    t = pl.LpVariable.dicts('t', ['p', 'q', 'r'], lowBound=0)
    target = {'p': 3.0, 'q': -2.0, 'r': 0.5}
    for k in a:
        prob += t[k] >= a[k] - target[k], f'pos_{k}'
        prob += t[k] >= target[k] - a[k], f'neg_{k}'
    prob += a['p'] + a['q'] + a['r'] == 0.0, 'sum_zero'
    prob += a['p'] - a['q'] <= 4.0, 'spread_hi'
    prob += a['p'] - a['q'] >= -4.0, 'spread_lo'
    prob += pl.lpSum(t.values()) + 7.0
    return prob, dict(a=a)


CLASSIC = ('whiskas', 'transport', 'keyrate', 'cashflow', 'credit', 'knapsack', 'elastic',
           'infeasible', 'unbounded', 'free_and_equality')


# ---------------------------------------------------------------- PuLP 4's spelling

def whiskas4(pl):
    """The Whiskas blend in PuLP 4's spelling (variables made by the problem)."""
    ing = ['CHICKEN', 'BEEF', 'MUTTON', 'RICE', 'WHEAT', 'GEL']
    costs = dict(zip(ing, [0.013, 0.008, 0.010, 0.002, 0.005, 0.001]))
    protein = dict(zip(ing, [0.100, 0.200, 0.150, 0.000, 0.040, 0.000]))
    fat = dict(zip(ing, [0.080, 0.100, 0.110, 0.010, 0.010, 0.000]))
    prob = pl.LpProblem('Whiskas4', pl.LpMinimize)
    x = prob.add_variable_dicts('Ingr', ing, lowBound=0)
    bonus = prob.add_variable('bonus', lowBound=0, upBound=1)
    prob += pl.lpSum([costs[i] * x[i] for i in ing]) - 0.01 * bonus, 'cost'
    prob += pl.lpSum([x[i] for i in ing]) == 100, 'PercentagesSum'
    prob += pl.lpSum([protein[i] * x[i] for i in ing]) >= 8.0, 'ProteinRequirement'
    prob += pl.lpSum([fat[i] * x[i] for i in ing]) >= 6.0 + bonus, 'FatRequirement'
    return prob, dict(x=x, bonus=bonus)


def transport4(pl):
    wh, bars = ['A', 'B'], ['1', '2', '3']
    supply, demand = {'A': 600, 'B': 700}, {'1': 500, '2': 300, '3': 400}
    cost = {('A', '1'): 2, ('A', '2'): 4, ('A', '3'): 5, ('B', '1'): 3, ('B', '2'): 1,
            ('B', '3'): 3}
    prob = pl.LpProblem('Transport4', pl.LpMinimize)
    v = prob.add_variable_dicts('Route', (wh, bars), lowBound=0)
    prob += pl.lpSum(v[w][b] * cost[w, b] for w in wh for b in bars)
    for w in wh:
        prob += pl.lpSum(v[w][b] for b in bars) <= supply[w], f'supply_{w}'
    for b in bars:
        prob += pl.lpSum(v[w][b] for w in wh) >= demand[b], f'demand_{b}'
    return prob, dict(route={f'{w}{b}': v[w][b] for w in wh for b in bars})


def keyrate4(pl, b=None, q=None, liab=None):
    """Cookbook mandate (i) element by element in PuLP 4's spelling (MANDATE-API.md §1, left)."""
    from cookbook import data
    b = b or data.bonds()
    q = data.book(b) if q is None else q
    liab = liab or data.liabilities(b, q)
    n, K = b.n, range(5)
    prob = pl.LpProblem('key_rates', pl.LpMaximize)
    buy = prob.add_variable_dicts('buy', range(n), lowBound=0)
    sell = prob.add_variable_dicts('sell', range(n), lowBound=0)
    for i in range(n):
        sell[i].upBound = float(q[i])
    cash = prob.add_variable_dicts('cash', range(2), lowBound=0)
    under = prob.add_variable_dicts('under', K, lowBound=0)
    over = prob.add_variable_dicts('over', K, lowBound=0)
    for j in K:
        under[j].upBound = over[j].upBound = float(0.1 * liab.kr[j])
    post = [float(q[i]) + buy[i] - sell[i] for i in range(n)]
    total = float(q @ b.price) + 100.0
    for c in range(2):
        rows = [i for i in range(n) if b.ccy[i] == c]
        prob += (cash[c] == 50.0 - pl.lpSum((b.price[i] + b.cost[i]) * buy[i] for i in rows)
                 + pl.lpSum((b.price[i] - b.cost[i]) * sell[i] for i in rows)), f'cash_{c}'
    for j in K:
        prob += (pl.lpSum(b.kr[i, j] * post[i] for i in range(n)) + under[j] - over[j]
                 == liab.kr[j]), f'kr_{j}'
    for k in np.unique(b.issuer):
        prob += (pl.lpSum(b.price[i] * post[i] for i in range(n) if b.issuer[i] == k)
                 <= 0.25 * total), f'issuer_{k}'
    prob += pl.lpSum(b.price[i] * (buy[i] + sell[i]) for i in range(n)) <= 0.5 * total, \
        'turnover'
    prob += (pl.lpDot(list(b.carry), post) - pl.lpSum(under.values())
             - pl.lpSum(over.values())), 'carry'
    return prob, dict(cash=cash, buy=buy)


PULP4 = ('whiskas4', 'transport4', 'keyrate4')


# ---------------------------------------------------------------- running one

def run(pl, name, solver=None):
    """Solve model ``name`` with module ``pl``; a JSON-able summary."""
    prob, coll = globals()[name](pl)
    res = prob.solve(solver) if solver is not None else prob.solve()
    status = int(getattr(res, 'status', res))
    vals = {}
    for cname, c in coll.items():
        items = c.items() if hasattr(c, 'items') else [('', c)]
        for k, v in items:
            vals[f'{cname}|{k}'] = v.varValue
    cons = prob.constraints() if callable(prob.constraints) else prob.constraints
    if isinstance(cons, dict) or hasattr(cons, 'items'):
        cons = list(cons.items())
    else:
        cons = [(c.name, c) for c in cons]
    duals = {n: (c.pi, c.slack) for n, c in cons}
    obj = pl.value(prob.objective)
    return dict(status=status, objective=None if obj is None else float(obj), values=vals,
                duals=duals)
