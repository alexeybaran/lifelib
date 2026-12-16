from regression import trial
import sys
def edit(case,c):
    c['expenses']=c['expenses'].rstrip()+' + fee_helper(t)\n'
    c['fee_helper']=f'def fee_helper(t):\n    return {float(case)} * premiums(t - 2) if t >= 2 else 0.0\n'
def prepare(root): pass
trial(sys.argv[1],sys.modules[__name__])
