import json
F=__import__("os").environ["SECH_WORK"] + "/final/"
s=json.load(open(F+"sizes.json")); t=json.load(open(F+"table.json")); g=json.load(open(F+"grid.json"))
order=["Term_US_SEC","ULB_UK_SEC","CI_UK_SEC","WholeLife_US_SEC","Term_UK_SEC","SPIA_US_SEC","WOL_UK_SEC","UL_US_SEC","IP_UK_SEC","PA_UK_SEC","ULSG_US_SEC","WP_UK_SEC","VUL_US_SEC","DIA_US_SEC","IUL_US_SEC","FIA_US_SEC","VA_US_SEC","RILA_US_SEC","MYGA_US_SEC"]
acc={"CI_UK_SEC":"64 ⁴","Term_UK_SEC":"64 ⁴","DIA_US_SEC":"36 ⁵","MYGA_US_SEC":"0; 60 ⁶"}
print("| model | Data lines/cells: released → tables-only | Projection lines/cells: released → tables-only | code lines changed (Data; Projection) | values bit-identical | released on eb7fcc4 | released on ea86cae | tables-only on ea86cae | ratio (a) | ratio (b) | translate warnings | grid: calls, different | array accidents |")
print("|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---|")
tot=dict(v=0)
for m in order:
    D,P=s[m]["Data"],s[m]["Projection"]; r=t[m]; i=r["ir"]; gg=g[m]
    w=r["check"][0]; ws=f"{w} ¹" if w else "0"
    route=" ²" if r["route"]=="translate-only" else ""
    print(f"| {m[:-4]}{route} | {D['released']['code_lines']:,}/{D['released']['cells']} → {D['higher']['code_lines']:,}/{D['higher']['cells']} | "
          f"{P['released']['code_lines']:,}/{P['released']['cells']} → {P['higher']['code_lines']:,}/{P['higher']['cells']} | "
          f"+{D['changed_lines']['added']}/−{D['changed_lines']['removed']}; +{P['changed_lines']['added']}/−{P['changed_lines']['removed']} | "
          f"{r['values'][0]:,} of {r['values'][1]:,} | {i['released_eb']:,.0f} | {i['released_ea']:,.0f} | {i['tables_ea']:,.0f} | {i['a']:.3f} | {i['b']:.3f} | {ws} | "
          f"{gg['calls']:,}, {gg['diff']} | {acc.get(m,'0')} |")
def T(sp,k): return sum(s[m][sp][k]['code_lines'] for m in order), sum(s[m][sp][k]['cells'] for m in order)
def C(sp,k): return sum(s[m][sp]['changed_lines'][k] for m in order)
a=[t[m]['ir']['a'] for m in order]; b=[t[m]['ir']['b'] for m in order]
print(f"| **all 19** | {T('Data','released')[0]:,}/{T('Data','released')[1]:,} → {T('Data','higher')[0]:,}/{T('Data','higher')[1]:,} | {T('Projection','released')[0]:,}/{T('Projection','released')[1]:,} → {T('Projection','higher')[0]:,}/{T('Projection','higher')[1]:,} | +{C('Data','added'):,}/−{C('Data','removed'):,}; +{C('Projection','added'):,}/−{C('Projection','removed'):,} | all | | | | {min(a):.3f}–{max(a):.3f} | {min(b):.3f}–{max(b):.3f} | | {sum(g[m]['calls'] for m in order):,}, 0 | |")
