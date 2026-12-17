"""Recompute the native transfer comparison from preserved diagnostic receipts."""
from pathlib import Path
import json
from migration_evidence import audit_saved

HERE=Path(__file__).resolve().parent


def report():
    lines=['# MYGA transfer development measurements','',
           'Every row uses 11,200 policies, 16 fields and one worker. Times are the fastest of three warm passes in seconds. Recovery divides the control time by the converted time. H denotes the pinned control and F denotes the conversion. Each row is a separate pair.','',
           '| Build | Language | Mode | Order | H (s) | F (s) | F policies/s | Recovery |',
           '|---|---|---|---|---:|---:|---:|---:|']
    controls={}
    for variant in ('native','compact','inline','memo'):
        directory=HERE/'evidence'/variant
        if not directory.exists():
            continue
        audit_saved(directory)
        for row in map(json.loads,(directory/'transfer.jsonl').read_text().splitlines()):
            if 'error' in row:
                continue
            k=row['route'],row['mode']
            if (row['policies'],row['fields'],row['workers'],row['case'])!=(11200,16,1,'myga-transfer'):
                raise ValueError('workload drift')
            if controls.setdefault(k,row['H']['artifact'])!=row['H']['artifact']:
                raise ValueError('control drift')
            h,f=[min(row[x]['runs_s']) for x in 'HF']
            language={'C':'C#','J':'Julia'}[row['route']]
            mode={'cpu':'Loop','recursive':'Recursive'}[row['mode']]
            jit=row['F']['stamp']['settings']['DOTNET_TC_QuickJitForLoops']
            name=variant if jit!='0' else variant+' (release JIT)'
            lines.append(f"| {name} | {language} | {mode} | {row['order']} | {h:.4f} | {f:.4f} | {11200/f:,.0f} | {h/f:.1%} |")
    lines.extend(['','These pairs are exploratory. The controls are unchanged across builds. Process order, background load and JIT state can affect individual pairs. The release JIT setting disables quick compilation of loops and enables tiered PGO and server GC for both .NET processes.','','The first Julia loop control launch failed because its package depot did not include JSON. The failed attempt is retained. The successful retry used the existing control depot. The compact C# recursive wrapper exited with a shell error after writing both pairs during a script edit. Both worker processes in each pair exited successfully and their output and artifact checks passed.',''])
    return '\n'.join(lines)


if __name__=='__main__':
    print(report(),end='')
