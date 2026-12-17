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
import tree_sitter_bash
import tree_sitter_c_sharp
import tree_sitter_cpp
import tree_sitter_julia
import tree_sitter_python

from ownership import reconcile
from cost_sources import extra_sources, dependencies, obligations
from cost_tables import phase, origins, report
from cost_checks import reductions
from cost_handover import converter_sources

STUDY=Path(__file__).resolve().parents[2]
LANGUAGES={'py':tree_sitter_python,'jl':tree_sitter_julia,'cs':tree_sitter_c_sharp,'sh':tree_sitter_bash,
           'cpp':tree_sitter_cpp,'h':tree_sitter_cpp}


def measures(text,lang):
    """Mask actual comments without interpreting comment delimiters inside literals."""
    # Lexical substitutions preserve occupied lines while resolving syntax
    # ambiguities in the census parser. Compilers still receive the original.
    if lang=='jl':
        text=re.sub(r'(?<!:):(if|elseif|for|while|let|return|function)\b',r':kw_\1',text)
        # Julia permits primitive as an identifier outside a type declaration.
        text=re.sub(r'^(\s*)primitive(?= = Symbol\()',r'\1local_key',text,flags=re.M)
        text=re.sub(r'(?<=counts, )primitive(?=\))','local_key',text)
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
    tokens=[]
    templates=[]
    stack=[tree.root_node]
    while stack:
        node=stack.pop()
        doc=lang=='jl' and node.type=='string_literal' and node.parent.type in ('source_file','module_definition','compound_statement') and node.next_named_sibling is not None
        # The second literal in each timing edit is a maintained C# body,
        # not one opaque Bash token. Keep the target literal in the shell.
        embedded=(lang=='sh' and node.type=='raw_string' and node.parent.type=='command'
                  and node.parent.children[0].text==b'replace_timing_anchor'
                  and node==node.parent.children[-1])
        if embedded:
            templates.append((node.start_point.row,measures(node.text[1:-1].decode(),'cs')))
        if 'comment' in node.type or doc or embedded:
            for i in range(node.start_byte,node.end_byte):
                if mask[i]!=10:
                    mask[i]=32
        else:
            if node.child_count==0 and node.end_byte>node.start_byte:
                tokens.append((node.start_point.row+1,node.start_byte,node.end_byte))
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
    occupied=set()
    normalized=set()
    for i,line in enumerate(mask.split(b'\n'),1):
        content=line.strip()
        if not content:
            continue
        occupied.add(i)
        if re.fullmatch(rb'[(){}\[\],;]+',content):
            continue
        if lang=='jl' and content in (b'end',b'end;'):
            continue
        if lang=='sh' and content in (b'fi',b'esac',b'done'):
            continue
        normalized.add(i)
    counts=Counter(i for i,start,end in tokens if mask[start:end].strip())
    for offset,(body,sloc,body_tokens) in templates:
        occupied.update(i+offset for i in body)
        normalized.update(i+offset for i in sloc)
        counts.update({i+offset:n for i,n in body_tokens.items()})
    return occupied,normalized,counts


def code_lines(text,lang):
    return measures(text,lang)[0]


def sources():
    p5='native-performance-recovery/'
    gpu='gpu-pilot/'
    def unit(route,file,*ranges):
        return route,file,(STUDY/file).read_text(),ranges,''
    yield from extra_sources(STUDY)
    yield from converter_sources(STUDY)
    yield unit('PCJ','platform-choice/poc7/revision.py',(1,'E8'))
    yield unit('J','platform-choice/poc7/canonical.jl',(1,'E8'))
    yield unit('P','platform-choice/poc7/bookcheck.py',(1,'E6'))
    yield unit('P','platform-choice/p/normalize.py',(1,'E3'))
    yield unit('P','platform-choice/p/run.py',(1,'X'),('def live(','E6'),
               ("base = model.new_space('Projection'",'E1'),('def check_cycles(','E3'),
               ('def capture(','E8'),('def project(','E7'),('def identity(','E8'),
               ('def run(case,','I'),("name = 'myga' if case",'X'),('cfg, book, schema = e.stage','E6'),
               ('model = mx.new_model()','E1'),('selected = {k: s','X'),
               ('labels = e.RULES','E7'),("elif mode == 'cpu':",'E3'),('strict_types(stage)','E2'),
               ("if case.endswith('-alternate') or os.getenv('P7_REUSE'):\nprevious =", 'E8'),
               ('for path in (binary, plan,','I'),('if identity(artifacts,','E8'),
               ("binary = artifacts / 'pilot'",'I'),('verify_identity(artifacts,','E8'),
               ('for src, dst in zip(','I'),("np.zeros(schema['points']", 'E7'),('model.close()','I'))
    yield unit('P','end-to-end-trial/py/compiler.py',(1,'E3'),(59,'E2'),(66,'X'),(84,'E2'))
    yield unit('P','authoring-trial/lower.py',(1,'E3'))
    yield unit('P','verified/derive.py',(1,'E1'))
    for name,role in [('model','E1'),('schedule','E3'),('stable_forms','E2'),('absint','E2'),('export_schedule','E5')]:
        yield unit('P',gpu+'looptool/'+name+'.py',(1,role))
    yield unit('P',gpu+'backends/reference/precision.py',(1,'E2'))
    yield unit('P',gpu+'backends/cpp/gen.py',(1,'E5'))
    yield unit('P',gpu+'backends/cpp/pyrt.h',(1,'E6'))
    yield unit('P',gpu+'backends/cpp/host/pilot.cpp',(1,'E7'),(153,'X'))
    yield unit('C',p5+'cs/Compiler.cs',(1,'E8'),('public static Compiled Compile(','E1'),
               ('foreach(var cast in method.','E2'),('var bind=clock.','E3'),
               ('var rewritten=recursive','E4'),
               ('bool pilot = Environment.GetEnvironmentVariable(','E3'),('if (pilot)','E4'),
               ('var emitter = new ScheduledEmitter(','E5'),('Directory.CreateDirectory(folder)','E8'))
    yield unit('C',p5+'cs/RecursiveEmitter.cs',(1,'E4'),('internal static bool SupportsToolkit(','E2'),
               ('public static void Append(','E4'),('bool handover = cache','E3'),
               ('if (hot && scalar)','E4'),('int width = parameters.Count == 1','E3'),
               ('layout.Add(new { label, type, storage = "direct-epoch"','E4'),
               ('var keys = parameters.Select','E3'),('layout.Add(new { label, type, storage = "Pilot.Runtime.','E4'))
    yield unit('C',p5+'cs/ScheduledEmitter.cs',(1,'E3'),('public SyntaxNode PoisonDemandMethods','E5'),
               ('private Phase Add(','E3'),('formula = formula.ReplaceNodes(reads,','E5'),
               ('VerifyDomainMethod(method, domain.Clock)','E3'),('private static string Slot(','E5'),
               ('private bool ExcludesOrdinaryMonth(','E3'),('private SemanticModel Semantic =>','E1'))
    yield unit('C',p5+'cs/Runtime.cs',(1,'E1'),(22,'E4'),('protected static long Exact','E6'),('public struct Slot<','E4'))
    yield unit('C',p5+'cs/Timing.cs',(1,'I'),('public sealed partial class InputBook','E6'),
               ('static class Timing','X'),('public static int Run(','E7'),('string name=label switch','X'),
               ('string? cache = Environment','E8'),('using var contract=JsonDocument','E6'),
               ('var workers=Enumerable.Range','E7'),('var warmup_s=Pass()','X'),
               ('if(!sums[0].All','E7'),('var packed=MemoryMarshal.AsBytes(sums','I'),
               ('Console.WriteLine(Json(new{handover','X'),('delegate long Accumulate','E7'),
               ('internal static void VerifyPilot(','E8'),('static int Replay(','E7'),('void CheckWorkers()','X'),
               ('var packed=MemoryMarshal.AsBytes(result','I'),('Console.WriteLine(Json(new{driver=','X'))
    yield unit('C',p5+'cs/Program.cs',(1,'I'),('if(cases is ["--source",','E8'),
               ('if(cases.FirstOrDefault()=="timing")','I'),('var revision=','E6'),
               ('foreach(string mode in modes)','E8'),('var book=Data(width)','E7'))
    yield unit('C','native-study/cs/InputBook.cs',(1,'E6'))
    yield unit('J',p5+'jl/NativeCells.jl',(1,'E1'),(30,'E2'),(47,'E1'),(115,'E4'),(296,'E3'),(339,'E4'),(453,'E1'))
    yield unit('J',p5+'jl/clock.jl',(1,'E3'))
    yield unit('J',p5+'jl/profile.jl',(1,'X'))
    yield unit('J',p5+'jl/loop.jl',(1,'E3'),(21,'E5'),('function literal(','E3'),
               ('function emit_step_body(','E5'),('function temporal_schedule(','E3'),
               ('function slot_index(','E5'),('function bool_scan_tail(','E3'),
               ('function lower_period_scans!(','E5'),('function key_guards(','E3'),
               ('@inline scheduled_power(','E6'),('function cache_powers!(','E5'),
               ('function leading_guard(','E3'),('@inline replay_pow(x,y)','E6'),
               ('function replay_formula(','E2'),('function replay_constants!','E3'),
               ('push!(code.args, :(@inline function $helper','E5'),
               ('function scheduled_report(','E3'),('defs = copy(m.DEFINITIONS)','E1'),
               ('graph = Dict{Instance,Vector{RelativeEdge}}','E3'),('function helper(name)','E1'),
               ('function pure(name)','E3'),('prior, problem = gensym(','E5'),
               ('function math_cost(expr)','E3'),('function body(node, visiting','E5'),
               ('haskey(graph, node) && return','E3'),('phases = NamedTuple[]','E5'))
    yield unit('J',p5+'jl/main.jl',(1,'E6'),('function build_model(','E1'),('function make_report(','E4'),
               ('function verify(','X'),('function cyclic!(','E7'),('function run(','E8'),
               ('function show_query(','X'),('function execute(','E8'),('if mode == "recursive"','E4'),
               ('code, make_policy = scheduled_report(','E5'),('native = sprint(show,','E8'))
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


def split_ranges(path,lines,ranges):
    # Markers on changing converter methods keep a new preamble or guard from
    # moving every later phase. Never guess which of several sites is intended.
    for start,*rest in ranges:
        if isinstance(start,str):
            anchors=start.splitlines()
            matches=[i+1 for i in range(len(lines)-len(anchors)+1)
                     if lines[i].lstrip().startswith(anchors[0]) and
                     all(lines[i+j].lstrip().startswith(anchor) for j,anchor in enumerate(anchors[1:],1))]
            if len(matches)!=1:
                raise ValueError(f'{path} expected one span boundary at {start}')
            start=matches[0]
        yield (start,*rest)


def census(dest):
    files={}
    texts={}
    spans=[]
    table=[]
    for route,path,text,ranges,product in sources():
        if path in files:
            raise ValueError('duplicate authoritative source '+path)
        try:
            files[path],sloc,tokens=measures(text,path.split('.')[-1])
        except ValueError as exc:
            raise ValueError(path) from exc
        lines=text.splitlines()
        texts[path]=(route,text)
        digest=hashlib.sha256(text.encode()).hexdigest()
        ranges=list(split_ranges(path,lines,ranges))
        starts=[entry[0] for entry in ranges]
        if starts[0]!=1 or starts!=sorted(set(starts)) or starts[-1]>len(lines):
            raise ValueError('invalid range in '+path)
        marks={}
        for i,(start,role,*subset) in enumerate(ranges):
            consumers=route if not subset else subset[0]
            if not consumers or set(consumers)-set(route) or len(subset)>1:
                raise ValueError('invalid consumer in '+path)
            end=ranges[i+1][0]-1 if i+1<len(ranges) else len(lines)
            for index in range(start,end+1):
                marks[index]=(role,consumers)
        if product and route=='C':
            for index in files[path]:
                if lines[index-1].lstrip().startswith(('[Cell(', '[FiniteKey(')):
                    marks[index]=('A',route)
        previous=None
        for index in sorted(files[path]):
            role,consumers=marks[index]
            segment=phase(path,role,index)
            if (role,segment,consumers)!=previous:
                spans.append(dict(source=path,role=role,first=index,last=index,owner='study',
                                  routes=consumers,rules=[path+'#'+role] if role.startswith('E') else []))
                table.append(dict(route=consumers,product=product,origin=path,sha256=digest,first=index,last=index,
                                  component=role,lines=0,sloc=0,tokens=0,phase=segment))
                previous=role,segment,consumers
            spans[-1]['last']=index
            table[-1]['last']=index
            table[-1]['lines']+=1
            table[-1]['sloc']+=int(index in sloc)
            table[-1]['tokens']+=tokens[index]
    # replay.sh copies every driver .cs file. Julia's driver includes its
    # native modules explicitly. A new helper must be classified before use.
    engine=STUDY/'native-performance-recovery'
    required=list((engine/'cs').glob('*.cs'))
    required.extend(file for file in (STUDY/'platform-choice/poc7').glob('csv_*')
                    if file.suffix in ('.py','.cpp','.h','.sh') and not file.stem.endswith('_test'))
    main=engine/'jl/main.jl'
    required.extend(main.parent/name for name in re.findall(r'\binclude\("([^"]+\.jl)"\)',main.read_text()))
    for file in required:
        if file.relative_to(STUDY).as_posix() not in files:
            raise ValueError('unclassified staged driver source '+str(file))
    totals=reconcile(files,spans,'PCJ')
    for route,counts in totals.items():
        del counts['rules']  # A component span is not a custom rule.
        for product in ('myga','va','ulsg'):
            for role in ('M','A'):
                counts[role+'_'+product]=sum(r['lines'] for r in table if route in r['route']
                                              and r['product']==product and r['component']==role)
        if sum(counts[role] for role in ('M','A','I','E','X'))!=sum(r['lines'] for r in table if route in r['route']):
            raise ValueError('file and role mismatch')
    origins(STUDY,table)
    report(dest,table,dependencies(STUDY,dest),obligations(texts))
    reductions(STUDY,dest,measures)
    with (dest/'spans.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(table[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(table)
    (dest/'components.json').write_text(json.dumps(totals,sort_keys=True,indent=2)+'\n')
    return totals


if __name__=='__main__':
    print(census(Path(sys.argv[1])))
