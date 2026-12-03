import json, sys
H=__import__("os").environ["SECH_WORK"] + "/"
pp=lambda f:(lambda d:(d["a"]["per_projection"]+d["b"]["per_projection"])/2)(json.load(open(f)))
for M in sys.argv[1:]:
    rel = H+f"tc/rel/{M}/ir.json" if M in ("IP_UK_SEC","MYGA_US_SEC","VUL_US_SEC","Term_US_SEC") else H+f"tc2/rel/{M}/ir.json"
    old = H+f"tc/w/{M}/ir.json" if M in ("IP_UK_SEC","MYGA_US_SEC","VUL_US_SEC","Term_US_SEC") else H+f"tc2/w/{M}/ir.json"
    v=json.load(open(H+f"tc3/{M}.values.json")); c=json.load(open(H+f"tc3/w/{M}/check.json"))
    t=pp(H+f"tc3/w/{M}/ir.json"); r=pp(rel); ref=pp(H+f"w/{M}.released.reference/ir.json"); o=pp(old)
    s=open(H+f"tc3/{M}.sites.log").read().strip().splitlines()[-1]
    print(f"{M}: values {v['bit_identical']}/{v['compared']} {v['ok']} | warn {c['translate_warnings']} strict {c['strict_exit']} live {c['compiled_equals_live']} pandas {c['pandas_calls_in_loop']} | {s} | ir {t:,.0f} (a) {t/ref:.4f} (b) {t/r:.4f}, before (b) {o/r:.4f}")
