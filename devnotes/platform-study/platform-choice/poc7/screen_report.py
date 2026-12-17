"""Publish descriptive rates from completed development pairs only."""
import csv
from pathlib import Path
import statistics
import sys
import campaign

def report(root):
    pairs=campaign.validate_history(root/'screen-pairs.jsonl',False)
    with (root/'development.csv').open('w',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(['block','case','route','mode','workers','policies','order',
                         'H_best_s','F_best_s','best_ratio','median_ratio','first_ratio',
                         'H_policies_s','F_policies_s','H_peak_kib','F_peak_kib','qualified'])
        for p in pairs.values():
            h,f=[p[k]['runs_s'] for k in 'HF']
            writer.writerow([*(p[k] for k in ('block','case','route','mode','workers','policies','order')),
                             min(h),min(f),min(h)/min(f),statistics.median(h)/statistics.median(f),
                             h[0]/f[0],p['policies']/min(h),p['policies']/min(f),
                             *(p[k]['stamp']['usage']['peak_kib'] for k in 'HF'),False])

if __name__=='__main__':
    report(Path(sys.argv[1]))
