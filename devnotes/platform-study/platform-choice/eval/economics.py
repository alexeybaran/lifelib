"""Exploratory setup + N cyclic reports. Shipped startup and cyclic passes differ."""
import csv
import math
import statistics

from statistics_p6 import load


def flip(setup_a, pass_a, setup_b, pass_b):
    """First positive integer where the initially more costly setup wins strictly."""
    if setup_a < setup_b:
        return flip(setup_b, pass_b, setup_a, pass_a)
    if pass_a >= pass_b:
        return None
    return math.floor((setup_a - setup_b)/(pass_b - pass_a))+1


def write(folder, out):
    if not (folder/'builds.jsonl').exists() or not (folder/'blocks.jsonl').exists():
        return
    builds={r['language']:r['through_check_s'] for r in load(folder/'builds.jsonl')}
    blocks=load(folder/'blocks.jsonl')
    if len(blocks)!=12:
        return
    with (out/'reuse.csv').open('w',newline='') as file:
        writer=csv.writer(file,lineterminator='\n')
        writer.writerow(['workers','route','setup_s','cyclic_s','N1_s','N10_s','N100_s',
                         'first_N_vs_p','first_N_vs_cs','first_N_vs_jl'])
        for w in [1,4]:
            run={r:statistics.median(b[r]['seconds'] for b in blocks if b['workers']==w)
                 for r in builds}
            for r in ('p','cs','jl'):
                writer.writerow([w,r,builds[r],run[r],*(builds[r]+n*run[r] for n in (1,10,100)),
                                 *(flip(builds[r],run[r],builds[x],run[x]) if x!=r else ''
                                   for x in ('p','cs','jl'))])
