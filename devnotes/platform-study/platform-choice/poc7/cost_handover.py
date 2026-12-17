"""Reconcile optional converter inputs with the actual staged bytes."""
import hashlib
import json
import os
from unittest.mock import patch
from pathlib import Path
import tempfile

import handover

# Raw imported files are kept intact even if only selected methods run.
# A tested removal would be necessary to claim a smaller retained scope.
ORACLE_IMPORTS={
    'Toolkit.cs':('C',handover.CS['Toolkit.cs'],
                  [(1,'E6'),(100,'E4'),(172,'E1'),(190,'E6'),(329,'X'),(354,'E4')]),
    'Util.cs':('C',handover.CS['Util.cs'],
               [(1,'I'),(38,'E6'),(81,'X'),(144,'E7')]),
    'GapR.cs':('C',handover.CS['GapR.cs'],[(1,'E6')]),
    'Cells.jl':('J',handover.JL,[(1,'E4'),(200,'E6'),(233,'E4'),(252,'E3'),
                                 (339,'E4'),(344,'X'),(355,'E1'),(420,'E2'),
                                 (482,'E4'),(560,'E1')]),
}


# Only Julia's native stager imports these pieces. Keep complete source
# hashes and line numbers. X identifies the remainder of each pinned blob.
POLICIES={'myga.jl':('myga',127),'va.jl':('va',166),'unseen.jl':('ulsg',118)}
REPLAY_IMPORTS={
    'proj_driver.jl':('J',(None,handover.KIT,'pilot/julia/src/proj_driver.jl'),
                      [(1,'X'),('# a quantity =','E7'),('"Inputs of a book:','X')]),
    'ModelIO.jl':('J',(None,handover.KIT,'pilot/julia/src/ModelIO.jl'),
                  [(1,'X'),('function select_policies(','E6'),(90,'X')]),
    'runtime.jl':('J',(handover.STUDY,handover.LOOP,'devnotes/platform-study/gpu-pilot/backends/julia/src/runtime.jl'),
                  [(1,'E6')]),
    **{name:('J',(None,handover.KIT,'pilot/julia/model/'+name),
             [(1,'X'),('const POLICY_FIELDS =','A'),(line+1,'X')])
       for name,(_,line) in POLICIES.items()},
}
IMPORTS=ORACLE_IMPORTS|REPLAY_IMPORTS


def canonical(spec):
    repo,_,path=spec
    return 'kit/'+path if repo is None else path.removeprefix('devnotes/platform-study/')


def verify_staging(study,dest,compact=False,*,memo=False,wide=False,turbo=False,reuse=False,flush=False,interior=False,dense=False,mode=""):
    """Reconstruct expected imports with the audit oracle, independently of native deployment."""
    receipts={}
    for language in ('cs','jl'):
        tree=dest/language
        tree.mkdir()
        local=study/'native-performance-recovery'/language
        inputs=sorted(local.glob('*.cs')) if language=='cs' else [local/name for name in ('NativeCells.jl','main.jl')]
        for file in inputs:
            (tree/file.name).write_bytes(file.read_bytes())
        flag='1' if compact else '0'
        with patch.dict(os.environ,POC7_COMPACT=flag,POC7_PILOT_SPACE=flag,
                        POC7_FULL_MEMO=str(int(memo)),POC7_WIDE=str(int(wide)),
                        POC7_TURBO=str(int(turbo)),POC7_VA22=str(int(reuse)),POC7_FLUSH=str(int(flush)),POC7_INTERIOR=str(int(interior)),POC7_RANGE=str(int(dense)),POC7_DENSE=str(int(dense)),POC7_REPORT_MODE=mode):
            handover.stage(language,tree)
        if language=='cs' and any((tree/file.name).read_bytes()!=file.read_bytes() for file in inputs):
            raise ValueError('different staged source in C# driver')
        expected_files={file.name for file in inputs}|(set(handover.CS) if language=='cs' else set())
        if {file.name for file in tree.iterdir()}!=expected_files|{'handover.json'}:
            raise ValueError('unexpected staged files')
        entries=json.loads((tree/'handover.json').read_text())
        expected=[]
        for name,(route,spec,ranges) in ORACLE_IMPORTS.items():
            if name.split('.')[-1]!=language:
                continue
            path=canonical(spec)
            data=handover.source(*spec)
            expected.append(dict(path=spec[2],revision=spec[1],sha256=hashlib.sha256(data).hexdigest()))
            if language=='cs':
                if (tree/name).read_bytes()!=data:
                    raise ValueError('different staged source '+path)
            else:
                container=(study/'native-performance-recovery/jl/NativeCells.jl').read_bytes()
                if (tree/'NativeCells.jl').read_bytes()!=container.replace(b'# POC7_PILOT_CELLS',data):
                    raise ValueError('different staged source '+path)
                sink=(study/'platform-choice/poc7/j_experiment_sum.jl').read_bytes()
                if not sink or (tree/'main.jl').read_bytes().count(sink)!=1:
                    raise ValueError('missing or duplicate Julia reduction')
                main=(tree/'main.jl').read_bytes()
                adapter=(study/'platform-choice/poc7/pilot_space.jl').read_bytes()
                space=compact and mode!='cpu'
                if adapter.count(b'cells.INLINE_LIMIT[] = 2')!=1:
                    raise ValueError('missing or ambiguous Julia memo switch')
                if memo:
                    adapter=adapter.replace(b'cells.INLINE_LIMIT[] = 2',b'cells.INLINE_LIMIT[] = 0')
                for marker,enabled in (
                        (adapter,space),(b'const POC7_PILOT_SPACE = true',space),
                        (b'code, make_policy = space_report(',space),
                        (b'cells.INLINE_LIMIT[] = 2',space and not memo),
                        (b'const POC7_COMPACT = true',compact and mode!='recursive'),
                        (b'const POC7_WIDE = true',wide),(b'sum(p -> hasproperty(p, :recoveries)',wide),
                        (b'const POC7_TURBO = true',wide and turbo),
                        (b'const POC7_VA22 = true',wide and turbo and reuse),
                        (b'const POC7_FLUSH = true',wide and turbo and reuse and flush),
                        (b'function split_selectors(',space),
                        (b'const POC7_HANDOVER = true',True),
                        (b'values = WorkerTotals(partials, worker)',not interior),
                        (b'values = MonthlyTotals(partials, worker)',interior),
                        (b'const POC7_INTERIOR = true',interior),
                        (b'const POC7_DENSE = true',dense),(b'const POC7_RANGE = true',dense)):
                    if not marker or main.count(marker)!=int(enabled):
                        raise ValueError('incorrect staged Julia space adapter '+str(marker[:45]))
            if path in receipts:
                raise ValueError('repeated origin '+path)
            receipts[path]=(route,path,data.decode(),ranges,'')
        if sorted(entries,key=lambda r:r['path'])!=sorted(expected,key=lambda r:r['path']):
            raise ValueError('handover manifest mismatch')
    return receipts


def deployment_sources(study):
    """Classify maintained launchers and templates once, never their staged copies."""
    def unit(route,file,*ranges):
        return route,file,(study/file).read_text(),ranges,''
    p='platform-choice/poc7/'
    yield unit('PCJ',p+'replay.sh',(1,'I'),('if [[ ${1:-} == P ]];','I','P'),
               ('exec bash "$here/native_run.sh"','I','CJ'),('cd "$here/../../../.."','X'))
    yield unit('CJ',p+'native_run.sh',(1,'I'),('export POC7_CSV_ROOT=','E6'),
               ('mkdir -p "$RUN"','I'),('C) sdk=','I','C'),('J) sdk=','I','J'),
               ("*) echo 'Expected C or J'",'I'),('export POC7_HANDOVER=','E8'),
               ('export POC7_PILOT_SPACE=','E8','J'),('export CS_HANDOVER=','E8','C'),
               ('if [[ ${POC7_REPLAY:-0}','E8'),('export CS_PILOT_REPLAY=','E8','C'),
               ('elif [[ ${3:-} == recursive','E8','J'),('source "$here/runtime.sh"','I'),('entry=native_resident.sh','I','J'),
               ('entry=../cs/resident.sh','I','C'),('export POC7_RESIDENT_DRIVER=','E8','C'),
               ('bash "$here/$entry"','I'))
    yield unit('CJ',p+'runtime.sh',(1,'I'),('export JULIA_DEPOT_PATH=','I','J'),
               ('export DOTNET_NOLOGO=','I','C'))
    yield unit('C',p+'stage_native_cs.sh',(1,'I'),('toolkit=','E8'),
               ("replace_timing_anchor 'for(int",'E7'),("replace_timing_anchor 'var seconds=",'X'),
               ("printf '%s' \"$timing\" > \"$stage/Timing.cs\"", 'E8'))
    yield unit('C',p+'NativeEdits.cs',(1,'I'),('string revision =','E8'),
               ('if (Starts("V-elif"))','X'),('Console.OpenStandardOutput()','I'))
    yield unit('C',p+'native_cs.sh',(1,'I'),('edit=${CS_EDIT','E8'),
               ('root="$POC5_OUT/$id/','I'),('width=2','E8'),('book="$driver/books','E6'),
               ('sha256sum "$POC7_CSV_ROOT/$tables"','E8'),('cp -r "$book"/{data','E6'),
               ('S-grace) jq','X'),('ln -s "$product"','E8'),('report=full','X'),
               ('export CS_REPORT=','E8'),('totals=${6:-','X'),('check_hash "$totals"','E8'))
    yield unit('C','platform-choice/cs/resident.sh',(1,'I'),('driver=${POC7_RESIDENT_DRIVER','E6'),
               ('sha256sum "$POC7_CSV_ROOT/variable_annuity"','E8'),('cd "$work"','I'),
               ('cp "$here"/Resident.cs','E8'),('export HOME=','I'),
               ('if [[ -n ${POC7_CSV_ROOT:-} ]]; then sha256sum','E8'))
    yield unit('C','native-performance-recovery/cs/replay.sh',(1,'I'),
               ('if [[ -n ${CS_REUSE_DRIVER','E8'),('work=$(mktemp','I'),('sha256sum ./*.cs ./*.csproj','E8'),
               ('cp ../../native-study/cs/InputBook.cs','E6'),
               ('if [[ -n ${CS_EDIT:-} ]]; then cp','E8'),('entry=$PWD','I'),
               ("sed -i '/<ItemGroup>",'E8'),('export PATH=','I'),('/usr/bin/sha256sum','E8'),
               ('if [[ ${1:-} == build-driver','I'))
    yield unit('J',p+'stage_native.jl',(1,'E8'),('function stage_main(','E7'),
               ('enabled("DENSE")','E5'),('mode = get(ENV,','E8'),('if enabled("PILOT_SPACE")','E4'),
               ('if enabled("COMPACT")','E5'),('mark = repr(','X'),
               ('return "const POC7_HANDOVER','E8'))
    yield unit('J',p+'native_julia.sh',(1,'I'),('jq -e --arg id','E8'),
               ('RUN=$(realpath','I'),('base=$id edit=','E8'),('fixture=','E6'),
               ('if (( POC7_JL_BENCHMARK','X'),('mkdir -p "$RUN"','I'),
               ('artifacts=$(realpath','E8'),('if [[ $id == S-grace','X'),
               ("pattern='Dict()'",'E8'),('cd "$stage"','E6'),('shopt -s globstar','E8'))
    yield unit('J',p+'native_resident.sh',(1,'I'),('POC7_HANDOVER=0 bash','E8'),
               ('export POC5_JULIA_SCRATCH=','I'))
    yield unit('J',p+'native_resident.jl',(1,'I'),('function request(line)','E2'),
               ('function reply(','I'),('function launch(','E8'))
    yield unit('J','platform-choice/jl/stage.sh',(1,'I'),('file=$root/','E8'),
               ('if [[ ${POC7_JL_BENCHMARK','X'))
    yield unit('J','native-performance-recovery/jl/replay.sh',(1,'I'),('stage_csv_book()','E6'),
               ('if [[ ${BASH_SOURCE[0]}','I'),('product=va','E6'),
               ('threads=1','I'),('timing|profile)','X'),('julia="${STUDY_JULIA','I'),
               ('cp "$here/"{NativeCells','E8'),('if [[ -n ${POC7_CSV_ROOT:-} ]]; then\nif [[ -n ${P7_REUSE:-}','E6'),('cd "$stage"','E8'))
    yield unit('J',p+'edits.jl',(1,'I'),('function substitute(','E8'),
               ('if product ==','X'),('expense = only(match(','E1'),('println(substitute(replace','X'))
    yield unit('J','platform-choice/jl/edit.jl',(1,'I'),('function cell(','E1'),
               ('function edit(','E8'),('if product ==','X'))


def converter_sources(study):
    with tempfile.TemporaryDirectory() as work:
        sources=verify_staging(study,Path(work))
    # Split and prefix are C# options sharing the reuse Julia stage.
    # Inline and compact share a Julia stage. Memo, wide, turbo and reuse have
    # distinct rewrites, including route-specific stages for timed workers.
    for variant in ('compact','memo','wide','turbo','reuse','fast','interior','dense'):
        for mode in ('','cpu','recursive'):
            with tempfile.TemporaryDirectory() as work:
                staged=verify_staging(study,Path(work),True,memo=variant=='memo',
                                      wide=variant in ('wide','turbo','reuse','fast','interior','dense'),
                                      turbo=variant in ('turbo','reuse','fast','interior','dense'),reuse=variant in ('reuse','fast','interior','dense'),flush=variant in ('fast','interior','dense'),interior=variant in ('interior','dense'),dense=variant=='dense',mode=mode)
                if sources!=staged:
                    raise ValueError(variant+' stage uses different handover imports')
    yield from sources.values()
    for name,(route,spec,ranges) in REPLAY_IMPORTS.items():
        data=handover.source(*spec).decode()
        product=POLICIES[name][0] if name in POLICIES else ''
        yield route,canonical(spec),data,ranges,product

    def unit(route,file,*ranges):
        return route,file,(study/file).read_text(),ranges,''
    p='platform-choice/poc7/'
    from cost_checks import verify_python_staging
    with tempfile.TemporaryDirectory() as work:
        archive=verify_python_staging(study,Path(work))
    yield unit('P',archive,(1,'E5'),('def join(xs)','E3'),('def memo_site(','E5'),
               (268,'E6'),(275,'E8'))
    yield unit('P',p+'p_experiment.py',(1,'I'),(24,'X'),(35,'E5'),(36,'X'),
               ('def require(','E8'),('def patch_generator(','E5'),('if count:','X'),
               ("require('self.cached_site(",'E8'),('def transpose(','E7'),('def edit(','E5'),
               ("if 'count' in features:",'X'),("if 'transpose' in features:",'E7'),
               ("if 'no-lto' in features:",'X'),(129,'E8'),('def settings(','X'))
    yield unit('P',p+'gather_inline.py',(1,'E4'))
    yield unit('P',p+'p_wide.py',(1,'I'),('def cpp_stage(','E5'),('return dict(variant=','E8'),
               ('def recursive_stage(','E4'),("patch += change(src/'myga.py'",'E7'),
               ('def recursive_build(','E8'),('def turbo_enabled(','I'),('def turbo_gather(','E1'),
               ("if fields.get('idx')",'E2'),('reset=[]','E4'),('def turbo_stage(','E4'),
               ("patch+=change(src/'myga.py'",'E7'))
    yield unit('P',p+'loops.py',(1,'I'),('def amend(','X'),('def csv_enabled(','E6'),
               ('def prepare(','I'),("if side=='H':\nbase,matched=",'X'),
               ("elif side=='F':",'E8'),("if side=='H' and case in",'X'),
               ("if side=='F' and case=='base-2':",'E8'),("change(host,'#pragma omp for",'E7'),
               ("change(host,'    for (int r =",'X'),('env=dict(os.environ,PILOT_CXXFLAGS_EXTRA','I'),
               ('csv=csv_cpp.stage(','E8'),('wide=p_wide.cpp_stage(','I'),('result=dict(plan=','E8'),
               ('def run(','I'),('artifact=controls.digest(binary)','E8'),("folder=work/'runs'/",'I'),
               ("worker=controls.last_json(folder/",'E8'),('with np.load(','X'))
    yield unit('PCJ',p+'trial.py',(1,'X'),('def execute(','I'),('identity = dict(commit=','E8'),
               ("if route=='C':\ndriver=root/'native/cs/driver'",'E8','C'),("if route=='J':",'E8','J'),
               ('clean = not subprocess.check_output','E8'),('if work.exists():','X'))
    # A range can restrict its consumers. The common preamble still counts only once
    # across C and J together, and in full for either one on its own.
    yield from deployment_sources(study)
    # This independent audit oracle and the earlier gap experiment are
    # retained for comparison. Neither applies edits on the native path.
    yield unit('CJ',p+'handover.py',(1,'X'))
    yield unit('CJ',p+'nativebench.py',(1,'I'),('def stage_cs(','I','C'),
               ('for key,ref in','X','C'),('source=controls.digest(artifacts/','E8','C'),
               ("stamp=controls.invoke(cmd+['timing'",'X','C'),("if (worker['image']",'E8','C'),
               ('result=dict(case=case,mode=mode,runs_s=','X','C'),('def julia(','E8','J'),
               ('width=22 if case','X','J'),("artifact=(folder/'artifacts/",'E8','J'),
               ("expected=ref['values'][:,:width]",'X','J'),("if (worker['workers']",'E8','J'),
               ("controls.append(root/'jbench.jsonl'",'X','J'))
    yield unit('PCJ',p+'migration.py',(1,'X'),(13,'E8'),(25,'E8','P'),(29,'E8','C'),
               (36,'E8','J'),('import handover,hashlib','E8','CJ'),('def run(root,rows','X'),
               ('proof=wide_screen.shipped(','E8'),('pair.update(validation=','X'),
               ("if side=='F' and route=='J'",'X','J'),("if side=='F' and route=='C'",'E8','C'),
               ("pair['ratio']=",'X'))
    yield unit('PCJ',p+'campaign.py',(1,'X'),('def gate(','E8'),('def timed_side(','I'),
               ('migration.verify_mode(','E8'),("if spec['route']=='C' and spec['mode']=='cpu':",'E8','C'),
               ('def run(root,rows,phase','X'))
    yield unit('PCJ',p+'wide_screen.py',(1,'X'),('def shipped(','E8'),
               ("if route=='P' and mode=='recursive':",'E8','P'),('sub=Path(','E8'),
               ('def verify(record)','X'),("origin={'P':'effective.json'",'E8'),("for side in 'HF':",'X'),
               ("if record['route']=='C' and record['mode']=='cpu':",'E8','C'),("ratio=min(record['H']",'X'))
    yield unit('C',p+'cs_gap_emit.py',(1,'X'))
    yield unit('J',p+'j_experiment_sum.jl',(1,'E7'))
    yield unit('J',p+'stage_replay.jl',(1,'E8'))
    yield unit('J',p+'replay_driver.jl',(1,'E7'),('function check_projection!','E8'),
               ('function replay_loop(','E7'),('function replay_times(','X'))
    yield unit('J',p+'replay_schedule_test.jl',(1,'X'))
    yield unit('CJ',p+'pilot_evidence.py',(1,'X'))
    yield unit('CJ',p+'test_pilot_evidence.py',(1,'X'))
    yield unit('PCJ',p+'schedule_audit.py',(1,'X'))
    yield unit('PCJ',p+'semantic_audit.py',(1,'X'))
    yield unit('PCJ',p+'test_semantics.py',(1,'X'))
    yield unit('PCJ',p+'conformance/run.sh',(1,'X'))
    yield unit('P',p+'conformance/check.py',(1,'X'))
    yield unit('C',p+'conformance/Check.cs',(1,'X'))
    yield unit('J',p+'conformance/check.jl',(1,'X'))
    yield unit('C','native-performance-recovery/cs/PilotWindow.cs',(1,'E3'),('string name = $"PilotMember','E5'),
               ('private MethodDeclarationSyntax PrefixWindow(','E3'),('pilotScans.Add(phase.Id)','E5'))
    yield unit('J',p+'profile_allocations.jl',(1,'X'))
    yield unit('J',p+'test_pilot_replay.jl',(1,'X'))
    yield unit('J',p+'unary_slot.jl',(1,'E4'))
    yield unit('J',p+'pilot_space.jl',(1,'E4'),('function checked_space_fallback(','E8'),
               ('@inline function space_slot!','E4'),('struct SpacePowerBank','E6'),
               ('function replay_math!','E2'),
               ('function space_captures!','E1'),('function early_read(','E3'),
               ('function lower(node,env)','E4'),('function space_declarations(','E1'),('function oversized(','E3'),
               ('decls = Expr(:block)','E1'),('if space_turbo()','E3'),
               ('for c in sort!(collect(values(defs))','E4'),('function space_report(','E3'),
               ('cells = NativeCells.Cells','E4'),('engine = bytes2hex(','E8'),('holder = quote','E4'))
    yield unit('C','native-performance-recovery/cs/RecursivePilot.cs',(1,'E4'),
               ('var acyclic = RecursiveInline.Prove(','E3'),('foreach (var (label,method)','E4'),
               ('string Pack(IEnumerable<string>','E2'),('if (guard)\n{\ncode.AppendLine($$\"\"\"\nprivate readonly System.Collections.Generic.HashSet','E4'),
               ('bool integers = parameters.All(','E3'),('layout.Add(new { label,type,storage="Pilot.Runtime."','E4'))
    yield unit('C','native-performance-recovery/cs/PilotSchedule.cs',(1,'E3'),
               ('private ExpressionSyntax PilotRead(','E5'))
    yield unit('C','native-performance-recovery/cs/RecursiveInline.cs',(1,'E1'),
               ('var edges = cells.Values.ToDictionary','E3'),('var core = model.Compilation','E1'),
               ('bool Known(IOperation','E2'),('var safe = new HashSet','E3'),
               ('private static bool Primitive(','E2'))
    yield unit('C','native-performance-recovery/cs/RecursiveHot.cs',(1,'E8'),
               ('private static bool IsPower(','E2'),('public static SyntaxNode Prepare(','E4'),
               ('bool typed = RecursiveEmitter.SupportsToolkit','E3'),
               ('if (parameters.Count == 0 || current)','E4'))
    yield unit('C','native-performance-recovery/cs/HandoverSchedule.cs',
               (1,'E8'),('private HashSet<string> EmitPolicyKeys(','E3'),
               ('private readonly long[] stamp_{{name}}','E5'),('private bool CanMarkInputFailure(','E2'),
               ('private Dictionary<string,MethodDeclarationSyntax> PolicyConstants(','E3'),
               ('private static bool InlineBody(','E5'),('private static (int Lag,int Offset)? Retimed(','E3'),
               ('private static bool InlineReturn(','E5'),('private static int LocalLag(','E3'),('private int CacheHelpers(','E5'),
               ('private bool BoundRate(','E2'),('private const string RateCache','E6'),
               ('private bool BoundPower(','E2'),('public object Append(','E5'),
               ('private static string PowerCache(','E6'),('private sealed class MonthPart(','E3'),
               ('private void EmitHotLoop(','E5'),('const int partSize =','E3'),
               ('var clockGuards = new List<','E5'),
               ('var remaining = new int[ordered.Length]','E3'),('int powers = 0','E5'),
               ('var producer = phasesById[int.Parse(before.GetAnnotations(FixedRead)','E3'),
               ('string month = phase.Delay','E5'))
