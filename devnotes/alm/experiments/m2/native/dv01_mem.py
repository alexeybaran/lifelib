import sys, json, resource, threading
sys.setrecursionlimit(20000); threading.stack_size(268_435_455)
from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import compiled
def main():
    m = compiled.load('/root/alm_build/m2/native-analysis/dv01-9599')
    v = m.Valuation[11, 0, 1, -1]; a = m.Actual[0, 1]; mk = m.Market(12, 1, -1)
    out = {'sizeof_Valuation_item': sys.getsizeof(v), 'sizeof_Actual_item': sys.getsizeof(a),
           'sizeof_Market_item': sys.getsizeof(mk), 'sizeof_Outer': sys.getsizeof(m.Outer),
           'sizeof_ESG': sys.getsizeof(m.ESG), 'sizeof_Data': sys.getsizeof(m.Data)}
    r0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    pv = v.liability_pv()
    out['pv'] = pv
    out['cf_10'] = v.cashflow_at_offset(10)
    out['net_cf_20'] = v.net_cf(20); out['av_pp_20'] = v.av_pp(20)
    out['maxrss_MB'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(json.dumps(out))
t = threading.Thread(target=main); t.start(); t.join()
