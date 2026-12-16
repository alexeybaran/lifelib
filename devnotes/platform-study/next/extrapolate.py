"""Nonblind tests added after the lowering freeze. No adapter changes."""
from regression import *
import repair
class Challenge:
    prepare=repair.prepare
    fixture=repair.fixture
    def edit(case,c):
        if case=='upstream':
            c['phi_glwb_vix']=c['phi_glwb_vix'].replace('return phi_glwb_curr','return startup_rate(k)',1)
            c['startup_rate']='def startup_rate(k): return phi_glwb_curr * 1.04\n'
        elif case=='credit':
            c['av_pp']=c['av_pp'].replace('return total','return total + (2.5 if t == 1 and subaccount_count() > 2 else 0.0)')
        elif case=='two':
            repair.edit('credit',c)
        else: raise ValueError(case)
trial(sys.argv[1],Challenge)
