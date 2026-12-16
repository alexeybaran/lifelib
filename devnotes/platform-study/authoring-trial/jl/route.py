"""Materialize independent modeller edits, execute Julia, export bound Cell syntax."""
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]
sys.path.insert(0, str(STUDY / 'verified/julia'))
import run

BOOK = Path(os.environ.get("POC_BOOK", run.BOOK)).resolve()
CELLS = 'expenses phi_glwb phi_glwb_vix av_pp is_wd_year bonus_pp lapse_wd_factor'.split()


def source(case):
    model = run.SOURCE.read_text()
    methods = {}
    for name in CELLS:
        fn = re.search(r'    @cell (function '+name+r'\(.*?\n    end)', model, re.S)[1]
        methods[name] = re.sub(r'\(([kt])\)::', r'(\1::Int)::', fn)
    methods['is_wd_year'] = (HERE / 'annual.jl').read_text()
    methods['bonus_pp'] = methods['bonus_pp'].replace('wd_in_year(t)', 'is_wd_year(t)')
    methods['lapse_wd_factor'] = methods['lapse_wd_factor'].replace('is_wd_year(t)', 'is_wd_year(anniv_mth(t))')
    if case in ('withdrawal','current'):
        value = 'false' if case == 'withdrawal' else 'is_active(t) && is_wd_taken(t)'
        methods['is_wd_year'] = f'function is_wd_year(t::Int)::Bool\n return {value}\nend'
    if case == 'credit':
        methods['av_pp'] = methods['av_pp'].replace('return total','return total + (t == 0 && subaccount_count() == 3 ? 1.0 : 0.0)')
    if case in ('quarter', 'quarterdoc'):
        doc = '"VIX charge"\n' if case == 'quarterdoc' else ''
        methods['phi_glwb_vix'] = doc + methods['phi_glwb_vix'].replace('if k <= 1',
            'if k == 1 && subaccount_count() == 3\n return phi_glwb_curr + 0.001\n end\n if k <= 1')
    if case == 'fee':
        methods['phi_glwb_vix'] = methods['phi_glwb_vix'].replace('return phi_glwb_curr','return phi_glwb_curr + 0.001',1)
    rate = 0.02 if case in ('month2','amount2','override') else 0.01
    addition = ''
    if case in ('lag1','lag2'):
        lag = case[-1]
        addition = f'(t >= {lag} ? 0.01 * premiums(t - {lag}) : 0.0)'
    if case in ('month1','month2','override','restore'):
        addition = 'fee_by_month(t)'
        methods['fee_by_month'] = f'function fee_by_month(t::Int)::Float64\n return t >= 2 ? {rate} * premiums(t - 2) : 0.0\nend'
    if case in ('amount1','amount2'):
        addition = '(t >= 2 ? fee_by_amount(premiums(t - 2)) : 0.0)'
        methods['fee_by_amount'] = f'function fee_by_amount(x::Float64)::Float64\n return {rate} * x\nend'
    if case == 'guard':
        addition = 'fee_helper(t)'
        methods['fee_helper'] = 'function fee_helper(t::Int)::Float64\n return t >= 2 ? partial_fee(t) : 0.0\nend'
        methods['partial_fee'] = 'function partial_fee(t::Int)::Float64\n if t < 2\n throw(ErrorException("eager history"))\n end\n return 0.01 * premiums(t - 2)\nend'
    if case == 'preissue':
        addition = '(t >= 2 ? late_fee(t) : 0.0)'
        methods['late_fee'] = 'function late_fee(t::Int)::Float64\n if !is_active(t)\n throw(ErrorException("outside contract"))\n end\n return 0.01 * premiums(t - 2)\nend'
    if addition:
        methods['expenses'] = methods['expenses'].replace('* pols_if(t)', '* pols_if(t) + ' + addition)
    return '\n'.join(methods.values()) + '\n'


def project():
    schema = json.loads((BOOK / 'results.json' if (BOOK/'results.json').exists() else run.BOOK/'results.json').read_text())
    lines = []
    for j,k in enumerate(schema['quantities'],1):
        func,*args = schema['calls'][k]
        rest = ''.join(', refs.'+a if isinstance(a,str) else ', '+str(a) for a in args)
        lines.append(f'out[t+1,{j},row+1] = VA.{func}(p,t{rest})')
    labels = json.loads((STUDY / 'verified/contract.json').read_text())['discrete']['va']
    for j,k in enumerate(labels,1):
        call = f'VA.{k}(p,t)'
        if k == 'wd_in_year':
            call = f'(pointwise ? VA.is_wd_year(p,t) : {call})'
        lines.append(f'disc[t+1,{j},row+1] = {call}')
    return '\n'.join(lines)


def main(dest,*cases):
    out = Path(dest).resolve()
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)
        (path / 'inputs.jl').write_text(run.constructors())
        (path / 'report.jl').write_text('''function report(p,refs,pointwise)
    disc = zeros(Int64,735,22,23)
    out = zeros(735,20,23)
    ids = Int[]
    for row in 0:22
        NativeCells.reset!(p,row)
        push!(ids,VA.point_id(p))
        for t in 0:VA.proj_len(p)-1
''' + project() + '''
        end
    end
    return out,ids,disc
end
''')
        for case in cases:
            edit = Path(os.getenv('POC_EDITS',d)) / (case+'.jl')
            (out / (case+'.jl')).write_text(edit.read_text() if edit.exists() else source(case))
        subprocess.run(['julia','--startup-file=no','-O1', HERE/'capture.jl',run.NATIVE/'julia',BOOK/'data',path,out,*cases],check=True)
        for case in cases:
            bundle = json.loads((out / (case+'.capture')).read_text())
            cells = {}
            for name, info in bundle['binding'].items():
                key,kind = info['parameter']
                extra = name not in CELLS
                signature = key + (': '+TYPES[kind] if extra else '')
                ret = ' -> '+TYPES[info['result']] if extra else ''
                doc = '    """VIX charge"""\n' if info['doc'] else ''
                code = f'def {name}({signature}){ret}:\n' + doc + block(info.pop('body'),1)
                cells[name] = ast.unparse(ast.parse(code))+'\n'
            bundle['cells'] = cells
            (out/(case+'.json')).write_text(json.dumps(bundle,indent=2)+'\n')


TYPES = {'Int':'int','Float64':'float','Bool':'bool'}


def value(node):
    if not isinstance(node,list):
        return str(node)
    kind,*parts = node
    if kind == 'block' and len(parts) == 1:
        return value(parts[0])
    if kind == 'if':
        cond,yes,no = map(value,parts)
        return f'({yes} if {cond} else {no})'
    if kind == 'call':
        kind,*parts = parts
        if kind == '!':
            return f'(not {value(parts[0])})'
        if kind == ':':
            start,end = parts
            assert end[:2] == ['call','-'] and end[-1] == 1
            return 'range(' + ('' if start == 0 else value(start)+', ') + value(end[2])+')'
        if kind not in ['+','-','*','/','fld','<','>','==','<=','>=']:
            return kind+'('+', '.join(map(value,parts))+')'
    elif kind not in ('&&','||'):
        raise ValueError(node)
    op = {'&&':'and','||':'or','fld':'//'}.get(kind,kind)
    return '('+(' '+op+' ').join(map(value,parts))+')'


def block(node,level):
    kind,*parts = node
    pad = '    '*level
    if kind == 'block':
        return ''.join(block(sub,level) for sub in parts)
    if kind == 'for':
        (_,var,rng),body = parts
        return pad+f'for {var} in {value(rng)}:\n'+block(body,level+1)
    if kind in ('if','elseif'):
        test,body,*tail = parts
        text = pad+'if '+value(test)+':\n'+block(body,level+1)
        if tail:
            text += pad+'else:\n'+block(tail[0],level+1)
        return text
    if kind == '=':
        return pad+parts[0]+' = '+value(parts[1])+'\n'
    if kind == 'return':
        return pad+'return '+value(parts[0])+'\n'
    if kind == 'call' and parts[0] == 'throw':
        exc = parts[1]
        if exc[1] == 'DivideError':
            return pad+'raise ZeroDivisionError("float division by zero")\n'
        assert exc[1] == 'ErrorException'
        msg = exc[2] if isinstance(exc[2],str) else exc[2][-1]
        return pad+f'raise ValueError({msg!r})\n'
    raise ValueError(node)


if __name__ == "__main__":
    main(*sys.argv[1:])
