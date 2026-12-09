"""Variant files from each arrangement's r1.py by stated line edits.  Run from this directory."""
COMMON = {
    'r1_a': [("import modelx as mx\n", "import modelx as mx\nimport stubcore as core\nfrom user_code import sweep\n"),
             ("res = ", "R1.between = [core.prorata_funding, sweep]\nres = ")],
    'r1_b': [("res = ", "R1.detail_year = 11\nres = ")],
    'r1_c': [("import modelx as mx\n", "import modelx as mx\nfrom user_code import max_yield\n"),
             ("res = ", "R1.problem = max_yield\nres = ")],
    'r1_d': [("res = R1[0].result()", "R1.npaths = 9\nres = [R1[p].result() for p in range(9)]")],
}
R = {
    'bases': dict(COMMON, r1_f=[
        ("Outputs, Run\n", "Outputs, Run, FundingCells\n"),
        ("(Book, Market, Liabilities, Strategy, Outputs, Run)]",
         "(Book, Market, Liabilities, Strategy, Outputs, Run,\n                                                 FundingCells)]"),
        ("res = ", "R1.policies.formula = lambda: core.Policies([ax.cells_policy(M(), dq)], outputs(), floor)\nres = ")]),
    'copy': dict(COMMON, r1_f=[
        ("res = ", "R1.policies.formula = lambda: core.Policies([ax.cells_policy(M(), dq)], outputs(), floor)\nres = ")],
        # copy for a variant run beside the first: (c) next to R1
        r1_c_beside=[("import modelx as mx\n", "import modelx as mx\nfrom user_code import max_yield\n"),
                     ("res = R1[0].result()", "res = R1[0].result()\nR1c = R1.copy(m, 'R1c')\n"
                      "R1c.problem = max_yield\nres_c = R1c[0].result()")]),
}
for opt, vs in R.items():
    base = open(f'user/{opt}/r1.py').read()
    for v, edits in vs.items():
        s = base
        for old, new in edits:
            assert s.count(old) == 1, (opt, v, old)
            s = s.replace(old, new)
        open(f'user/{opt}/{v}.py', 'w').write(s)
