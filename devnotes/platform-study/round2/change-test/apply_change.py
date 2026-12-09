"""Round 2 change test: add a rider to VA_US_SEC (a copy outside the repository).

The rider ("EEB", an enhanced-earnings benefit charge) is a quarterly fee on the account value, collected by unit
cancellation with the other rider fees, so it sits inside the web of the account-value roll-forward:
  + 1 Reference   phi_eeb = 0.0025
  + 3 Cells       fee_eeb_pp_due(t), fee_eeb_pp(t), fees_eeb(t)
  ~ 3 formulas    charge_pp_due (adds the fee due), maint_fee_pp_due (the waiver test is after all riders),
                  charge_income (adds the fee income)
Usage: python apply_change.py UPSTREAM_PRODUCT_DIR OUT_PRODUCT_DIR      prints the lines touched
"""
import difflib, shutil, sys
src, out = sys.argv[1:3]
shutil.copytree(src, out, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*_nomx*", "build"))
path = out + "/VA_US_SEC/Projection/__init__.py"
old = open(path).read(); s = old
def rep(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)
rep("    return fee_glwb_pp_due(t) + fee_gmdb_pp_due(t) + maint_fee_pp_due(t)\n",
    "    return fee_glwb_pp_due(t) + fee_gmdb_pp_due(t) + fee_eeb_pp_due(t) + maint_fee_pp_due(t)\n")
rep("                    - fee_glwb_pp_due(t) - fee_gmdb_pp_due(t))\n",
    "                    - fee_glwb_pp_due(t) - fee_gmdb_pp_due(t) - fee_eeb_pp_due(t))\n")
rep("    return asset_charges(t) + fees_glwb(t) + fees_gmdb(t) + maint_fees(t)\n",
    "    return asset_charges(t) + fees_glwb(t) + fees_gmdb(t) + fees_eeb(t) + maint_fees(t)\n")
rep("\ndef fee_gmdb_pp(t):", '''
def fee_eeb_pp_due(t):
    """Quarterly enhanced-earnings rider fee due, on the account value before fees."""
    if not is_active(t) or depleted_open(t) or (not is_quarterly_anniv(t)):
        return 0.0
    return phi_eeb / 4.0 * av_pp_at(t, BEF_FEE)


def fee_eeb_pp(t):
    """The enhanced-earnings rider fee collected, scaled with the other charges."""
    return fee_eeb_pp_due(t) * charge_scale(t)


def fees_eeb(t):
    """Charge income from the enhanced-earnings rider, in-force weighted; 0.0 outside cover."""
    if not is_active(t):
        return 0.0
    return fee_eeb_pp(t) * pols_if(t)


def fee_gmdb_pp(t):''')
rep("\nphi_gmdb_max = 0.018\n", "\nphi_gmdb_max = 0.018\n\nphi_eeb = 0.0025\n")
open(path, "w").write(s)
d = [l for l in difflib.unified_diff(old.splitlines(), s.splitlines(), lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
print(f"model source lines touched: {sum(1 for l in d if l[0] == '+')} added, {sum(1 for l in d if l[0] == '-')} removed, in 1 file")
