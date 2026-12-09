"""Writes the variant files of each option from its r1.py by stated line edits (the edits are
the user's changes).  Run from this directory."""
R = {
 'n1': {
  'r1_a': [("import modelx as mx\n", "import modelx as mx\nimport stubcore as core\nfrom user_code import sweep\n"),
           ("res = ", "R1.between = [core.prorata_funding, sweep]\nres = ")],
  'r1_b': [("res = ", "R1.detail_year = 11\nres = ")],
  'r1_c': [("import modelx as mx\n", "import modelx as mx\nfrom user_code import max_yield\n"),
           ("res = ", "R1.problem = max_yield\nres = ")],
  'r1_d': [("res = R1[0].result()", "R1.npaths = 9\nres = [R1[p].result() for p in range(9)]")],
  'r1_f': [("m.Outputs, m.Run]", "m.Outputs, m.Run,\n                                 m.FundingCells]"),
           ("res = ", "R1.policies.formula = lambda: core.Policies([ax.cells_policy(M(), dq)], outputs(), floor)\nres = ")],
 },
 'n2': {
  'r1_a': [("import stubcore as core\n", "import stubcore as core\nfrom user_code import sweep\n"),
           ("Run.between = [core.prorata_funding]", "Run.between = [core.prorata_funding, sweep]")],
  'r1_b': [("Run.outputs = [core.aggregated('cls')]", "Run.outputs = [core.aggregated('cls'), core.detail(11)]")],
  'r1_c': [("import stubcore as core\n", "import stubcore as core\nfrom user_code import max_yield\n"),
           ("Run.strategy = core.FixedProportions()", "Run.strategy = core.Optimised(max_yield)")],
  'r1_d': [("Run.scen = core.paths(1, seed=7)", "Run.scen = core.paths(9, seed=7)"),
           ("res = Run[0].result()", "res = [Run[p].result() for p in range(9)]")],
  'r1_f': [("    Run.new_cells(formula=f)\n", "    Run.new_cells(formula=f)\nfor f in alm_formulas.FUNDING:\n    Run.new_cells(formula=f)\n"
            "Run.policies.formula = lambda: core.Policies([ax.cells_policy(M(), dq)], list(outputs), floor)\nRun.np = np\n")],
 },
 'n3': {
  'r1_a': [("import stubcore as core\n", "import stubcore as core\nfrom user_code import sweep\n"),
           ("res = ", "m.Run.between = [core.prorata_funding, sweep]\nres = ")],
  'r1_b': [("res = ", "m.Run.outputs = [core.aggregated('cls'), core.detail(11)]\nres = ")],
  'r1_c': [("import stubcore as core\n", "import stubcore as core\nfrom user_code import max_yield\n"),
           ("res = ", "m.Run.strategy = core.Optimised(max_yield)\nres = ")],
  'r1_d': [("res = m.Run[0].result()", "m.Run.scen = core.paths(9, seed=7)\nres = [m.Run[p].result() for p in range(9)]")],
  'r1_f': [("res = ", "m.Run.policies.formula = lambda: core.Policies([ax.cells_policy(M(), dq)], list(outputs), floor)\nres = ")],
 },
}
for opt, vs in R.items():
    base = open(f'user/{opt}/r1.py').read()
    for v, edits in vs.items():
        s = base
        for old, new in edits:
            assert s.count(old) == 1, (opt, v, old)
            s = s.replace(old, new)
        open(f'user/{opt}/{v}.py', 'w').write(s)
