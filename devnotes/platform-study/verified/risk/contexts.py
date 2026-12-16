"""Synthetic capped-context replay and retry checks. The fixed reduction is 13 doubles."""
from collections import OrderedDict
import gc
import json
import resource
import tracemalloc

import numpy as np
from probe import liabilities, scalar, rules, check


def run(cap, order, mode, repetitions=1):
    store = OrderedDict()
    misses = 0
    peak = 0
    def read(key):
        nonlocal misses, peak
        if key in store:
            store.move_to_end(key)
            return store[key]
        misses += 1
        if cap and len(store) == cap:
            store.popitem(last=False)
        row = scalar(liabilities[key[0]],key[1],1)
        if mode == 'selected':
            row = row[:13].copy()
        if mode != 'replay':
            store[key] = row
            peak = max(peak,len(store))
        return row

    gc.collect()
    tracemalloc.start()
    start = tracemalloc.take_snapshot()
    for _ in range(repetitions):
        store.clear()
        # A retained handle is a value key. Cancel before committing its contribution.
        handle = order[0]
        read(handle)
        for key in order[1:]:
            read(key)
        check(scalar(liabilities[handle[0]],handle[1],1)[:13], read(handle)[:13],record=False)
        total = np.zeros(13)
        seen = set()
        for key in order + [handle]:
            row = read(key)
            if key not in seen:
                total += row[:13]
                seen.add(key)
        assert len(seen) == len(order)
    live, high = tracemalloc.get_traced_memory()
    allocated = sum(t.count_diff for t in tracemalloc.take_snapshot().compare_to(start,'filename'))
    tracemalloc.stop()
    assert peak <= (cap or len(order))
    return total,dict(at_limit=cap, mode=mode, repeats=repetitions, misses=misses,
                      peak_rows=peak, cached_payload_bytes=sum(r.nbytes for r in store.values()),
                      live_bytes=live, peak_traced_bytes=high, net_blocks=allocated,
                      process_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    keys = [(i,m) for i in range(len(liabilities)) for m in rules['closes']]
    ref,base = run(None,keys,'memo')
    observations = [base]
    for order in ('adjacent','shuffled'):
        if order == 'shuffled':
            np.random.default_rng(42).shuffle(keys)
        for cap in (1,2,len(rules['closes'])):
            for mode in ('memo','selected','replay'):
                candidate,journal = run(cap,keys,mode,100 if cap==1 and mode=='memo' else 1)
                check(ref,candidate)
                observations.append(dict(order=order,**journal))
    print(json.dumps(observations,indent=2))
