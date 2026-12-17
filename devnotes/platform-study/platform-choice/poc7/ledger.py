"""Physical source census for the active checked workers, with explicit mixed spans.

This ledger is scoped to the listed sources. No credit for unreviewed exclusions.
"""
import ast
from collections import Counter
import csv
import hashlib
import re
import json
from pathlib import Path
import sys

from tree_sitter import Language, Parser
import tree_sitter_c_sharp
import tree_sitter_cpp
import tree_sitter_julia
import tree_sitter_python

from ownership import reconcile

STUDY=Path(__file__).resolve().parents[2]
LANGUAGES={'py':tree_sitter_python,'jl':tree_sitter_julia,'cs':tree_sitter_c_sharp,
           'cpp':tree_sitter_cpp,'h':tree_sitter_cpp}


def code_lines(text,lang):
    """Mask actual comments without interpreting comment delimiters inside literals."""
    # Lexical substitutions preserve occupied lines while resolving syntax
    # ambiguities in the census parser. Compilers still receive the original.
    if lang=='jl':
        text=re.sub(r'(?<!:):(if|elseif|for|while|let|return)\b',r':kw_\1',text)
    if lang=='cs':
        text=text.replace('BinaryExpressionSyntax or && or.', 'BinaryExpressionSyntax expr && expr.')
    if lang=='h':
        text=re.sub(r'^PILOT_(DEV|CONST) ', 'static ',text,flags=re.M)
    if lang=='cpp':
        text=text.replace('            else\n#endif\n            Month(', '            else {}\n#endif\n            Month(')
    data=text.encode()
    tree=Parser(Language(LANGUAGES[lang].language())).parse(data)
    if tree.root_node.has_error:
        raise ValueError(f'unparsed source in {lang}')
    mask=bytearray(data)
    stack=[tree.root_node]
    while stack:
        node=stack.pop()
        doc=lang=='jl' and node.type=='string_literal' and node.parent.type in ('source_file','module_definition','compound_statement') and node.next_named_sibling is not None
        if 'comment' in node.type or doc:
            for i in range(node.start_byte,node.end_byte):
                if mask[i]!=10:
                    mask[i]=32
        else:
            stack.extend(node.children)
    if lang=='py':
        lines=mask.split(b'\n')
        for node in ast.walk(ast.parse(text)):
            if isinstance(node,(ast.Module,ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)) and ast.get_docstring(node) is not None:
                doc=node.body[0]
                for i in range(doc.lineno-1,doc.end_lineno):
                    start=doc.col_offset if i==doc.lineno-1 else 0
                    end=doc.end_col_offset if i==doc.end_lineno-1 else len(lines[i])
                    lines[i][start:end]=b' '*(end-start)
        mask=b'\n'.join(lines)
    return {i for i,line in enumerate(mask.split(b'\n'),1) if line.strip()}


def sources():
    p5='native-performance-recovery/'
    gpu='gpu-pilot/'
    def unit(route,file,*ranges):
        return route,file,(STUDY/file).read_text(),ranges,''
    yield unit('PCJ','platform-choice/poc7/revision.py',(1,'E8'))
    yield unit('J','platform-choice/poc7/canonical.jl',(1,'E8'))
    yield unit('P','platform-choice/poc7/bookcheck.py',(1,'E6'))
    yield unit('P','platform-choice/p/normalize.py',(1,'E3'))
    yield unit('P','platform-choice/p/run.py',(1,'X'),(99,'E1'),(114,'E3'),(129,'E8'),(168,'E7'),(190,'E8'),(203,'X'))
    yield unit('P','end-to-end-trial/py/compiler.py',(1,'E3'),(59,'E2'),(66,'X'),(84,'E2'))
    yield unit('P','authoring-trial/lower.py',(1,'E3'))
    yield unit('P','verified/derive.py',(1,'E1'))
    for name,role in [('model','E1'),('schedule','E3'),('stable_forms','E2'),('absint','E2'),('export_schedule','E5')]:
        yield unit('P',gpu+'looptool/'+name+'.py',(1,role))
    yield unit('P',gpu+'backends/cpp/gen.py',(1,'E5'))
    yield unit('P',gpu+'backends/cpp/pyrt.h',(1,'E6'))
    yield unit('P',gpu+'backends/cpp/host/pilot.cpp',(1,'E7'),(153,'X'))
    yield unit('C',p5+'cs/Compiler.cs',(1,'E8'),(55,'E1'))
    yield unit('C',p5+'cs/RecursiveEmitter.cs',(1,'E4'))
    yield unit('C',p5+'cs/ScheduledEmitter.cs',(1,'E3'),(40,'E5'),(161,'E3'),(359,'E5'))
    yield unit('C',p5+'cs/Runtime.cs',(1,'E1'),(48,'E4'))
    yield unit('C',p5+'cs/Timing.cs',(1,'E7'))
    yield unit('C',p5+'cs/Program.cs',(1,'I'),(25,'E6'),(41,'E8'),(66,'E7'))
    yield unit('C','native-study/cs/InputBook.cs',(1,'E6'))
    yield unit('J',p5+'jl/NativeCells.jl',(1,'E1'),(112,'E4'),(290,'E1'))
    yield unit('J',p5+'jl/clock.jl',(1,'E3'))
    yield unit('J',p5+'jl/loop.jl',(1,'E3'),(21,'E5'),(99,'E3'),(169,'E5'),(226,'E3'),(279,'E5'))
    yield unit('J',p5+'jl/main.jl',(1,'E6'),(33,'E1'),(41,'E4'),(67,'X'),(100,'E7'),(132,'E8'),(147,'X'),(162,'E8'))
    for product,task in [('myga','myga'),('va','va'),('ulsg','unseen')]:
        path=f'round2/{task}-inputs/formulas.json'
        cells=json.loads((STUDY/path).read_text())['Projection']
        for name,text in cells.items():
            yield 'P',path+'#Projection.'+name+'.py',text,[(1,'M')],product
        for route,path in [('C',p5+'cs/models/'+product+'.cs'),('J','native-study/julia/models/'+product+'.jl')]:
            text=(STUDY/path).read_text()
            marker='[Cell(' if route=='C' else '@cells begin'
            first=next(i for i,s in enumerate(text.splitlines(),1) if marker in s)
            yield route,path,text,[(1,'A'),(first,'M')],product


def census(dest):
    files={}
    spans=[]
    table=[]
    for route,path,text,ranges,product in sources():
        if path in files:
            raise ValueError('duplicate authoritative source '+path)
        try:
            files[path]=code_lines(text,path.split('.')[-1])
        except ValueError as exc:
            raise ValueError(path) from exc
        lines=text.splitlines()
        digest=hashlib.sha256(text.encode()).hexdigest()
        marks={}
        for i,(start,role) in enumerate(ranges):
            end=ranges[i+1][0]-1 if i+1<len(ranges) else len(lines)
            for index in range(start,end+1):
                marks[index]=role
        if product and route=='C':
            for index in files[path]:
                if lines[index-1].lstrip().startswith(('[Cell(', '[FiniteKey(')):
                    marks[index]='A'
        previous=None
        for index in sorted(files[path]):
            role=marks[index]
            if role!=previous:
                spans.append(dict(source=path,role=role,first=index,last=index,owner='study',
                                  routes=route,rules=[path+'#'+role] if role.startswith('E') else []))
                table.append(dict(route=route,product=product,origin=path,sha256=digest,first=index,last=index,
                                  component=role,lines=0))
                previous=role
            spans[-1]['last']=index
            table[-1]['last']=index
            table[-1]['lines']+=1
    totals=reconcile(files,spans,'PCJ')
    for route,counts in totals.items():
        del counts['rules']  # A component span is not a custom rule.
        for product in ('myga','va','ulsg'):
            for role in ('M','A'):
                counts[role+'_'+product]=sum(r['lines'] for r in table if route in r['route']
                                              and r['product']==product and r['component']==role)
        if sum(counts[role] for role in ('M','A','I','E','X'))!=sum(r['lines'] for r in table if route in r['route']):
            raise ValueError('file and role mismatch')
    with (dest/'spans.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(table[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(table)
    (dest/'components.json').write_text(json.dumps(totals,sort_keys=True,indent=2)+'\n')
    return totals


if __name__=='__main__':
    print(census(Path(sys.argv[1])))
