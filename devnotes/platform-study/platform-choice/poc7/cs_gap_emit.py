"""Small deltas to an isolated copy of the checked .NET driver and emitter."""
import shutil

from incumbent import change, STUDY

REDUCTIONS=('standard','short','vector','fused')
VARIANTS=REDUCTIONS+('outline','shallow','pow','fused-pow','stable','counters','jit')

# Rebind the actual emitted Step methods, including calls introduced by helpers.
# Only replace static System.Math.Pow(double,double). Arguments remain ordered.
POWER_BIND=r'''
        var generatedTree=CSharpSyntaxTree.ParseText(gen.ToString(),path:"Generated.cs");
        var library=Build(CSharpSyntaxTree.ParseText(rewritten.ToFullString(),null,path),generatedTree);
        var binding=library.GetSemanticModel(generatedTree);
        var math=library.GetTypeByMetadataName("System.Math")!;
        var projection=library.GetTypeByMetadataName("NativeStudy.Models.Projection")!;
        var original=generatedTree.GetRoot();
        var powSites=original.DescendantNodes().OfType<InvocationExpressionSyntax>().Where(call =>
        {
            if (binding.GetOperation(call) is not IInvocationOperation op ||
                    binding.GetEnclosingSymbol(call.SpanStart) is not IMethodSymbol enclosing ||
                    enclosing.IsStatic || !SymbolEqualityComparer.Default.Equals(enclosing.ContainingType,projection))
                return false;
            var target=op.TargetMethod;
            return target.Name=="Pow" && target.IsStatic &&
                SymbolEqualityComparer.Default.Equals(target.ContainingType,math) &&
                target.ReturnType.SpecialType==SpecialType.System_Double && target.Parameters.Length==2 &&
                target.Parameters.All(p=>p.Type.SpecialType==SpecialType.System_Double) &&
                call.ArgumentList.Arguments.All(a=>a.NameColon is null);
        }).ToArray();
        if (powSites.Length==0) throw new InvalidDataException("No eligible bound power sites");
        int site=0;
        var mapped=original.ReplaceNodes(powSites,(_,node) => node.WithExpression(
            SyntaxFactory.IdentifierName("GapPow"+(site++)).WithTriviaFrom(node.Expression)));
        gen.Clear().Append(mapped.ToFullString());
        gen.AppendLine("public sealed partial class Projection {");
        for (int i=0;i<site;i++)
            gen.AppendLine($$"""
                private NativeStudy.GapPower gapSlot{{i}};
                private double GapPow{{i}}(double x,double y) => gapSlot{{i}}.Evaluate(x,y);
                """);
        gen.AppendLine("}");
'''

POWER_SLOT=r'''
public struct GapPower
{
    private double a,b,value;
    private int error;
    public double Evaluate(double x,double y)
    {
        // The toolkit raises flags where native Math.Pow can return a NaN or
        // infinity. Keep all exceptional inputs and signed zeros in Math.Pow.
        // A default-initialized slot cannot match a strictly positive base.
        if (!(x > 0) || y == 0 || !double.IsFinite(x) || !double.IsFinite(y))
            return Math.Pow(x,y);
        int flags=0;
        double result=Backend.R.PowM(x,y,ref a,ref b,ref value,ref error,ref flags);
        if(flags!=0) throw new ArithmeticException("unexpected positive-domain PowM flag");
        return result;
    }
    public static void Check()
    {
        var slot=new GapPower();
        double[] xs=[0.0,-0.0,-2.0,1.0,2.0,double.NaN,double.NegativeInfinity,double.PositiveInfinity];
        foreach(double x in xs)
            foreach(double y in xs.Concat(new[]{3.0,-3.0,0.5,1024.0}))
                for(int trial=0;trial<2;trial++)
                    if(BitConverter.DoubleToInt64Bits(slot.Evaluate(x,y))!=BitConverter.DoubleToInt64Bits(Math.Pow(x,y)))
                        throw new ArithmeticException("power cache regression");
    }
}
'''

VECTOR_REDUCTION=r'''int i=0;
                        int stride=System.Numerics.Vector<double>.Count;
                        for(;i<=length-stride;i+=stride)
                        {
                            var acc=new System.Numerics.Vector<double>(total,i);
                            (acc+new System.Numerics.Vector<double>(values,i)).CopyTo(total,i);
                        }
                        for(;i<length;i++) total[i]+=values[i];'''

# Keep EH and bounds in a separate method per phase. Deferred errors must
# remain per-slot and cannot be collapsed to one global policy flag.
OUTLINE=r'''            string guard = phase.Guard.Length > 0 ? " && " + phase.Guard : "";
            source.AppendLine($$"""
                if (tick >= {{phase.Delay}} && {{month}} < horizon + {{phase.Tail}}{{guard}})
                    Phase{{id}}(tick);
                """);'''

OUTLINE_METHOD=r'''
        string month = $"(tick - {phase.Delay})";
        string keys = string.Concat(phase.Keys.Select(key => $", {key}L"));
        source.AppendLine($$"""
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
            private void Phase{{id}}(long tick)
            {
                deferredFailure = null;
                activeMonth = {{month}};
                try { {{Slot(phase, month, "value")}} = Step{{id}}({{month}}{{keys}}); }
                catch (Exception ex) when (ex is ArgumentException or IndexOutOfRangeException or ArithmeticException)
                { deferredFailure = ex; }
                {{Slot(phase, month, "error")}} = deferredFailure;
            }
            """);'''

# A depth-one ring needs exactly two slots. Apply the same parity
# selection to values and deferred faults, including writes on an error.
SHALLOW=r'''        if (phase is { History: 1, Table: false })
        {
            foreach (string storage in new[]{"value","error"})
            {
                string kind=storage=="value" ? type : "Exception?";
                string name=storage+id;
                source.AppendLine($$"""
                    private {{kind}} {{name}}Even, {{name}}Odd;
                    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
                    private ref {{kind}} {{name}}At(long t)
                    {
                        if ((t & 1L) == 0) return ref {{name}}Even;
                        return ref {{name}}Odd;
                    }
                    """);
            }
        }
        else
'''

COUNTER_DECLARATIONS=r'''
        var resetTicks=new long[threads];
        var projectionTicks=new long[threads];
        var reductionTicks=new long[threads];
        var active=new long[threads];
        long mergeTicks=0;
        int gc0=GC.CollectionCount(0),gc1=GC.CollectionCount(1),gc2=GC.CollectionCount(2);
        long bytes=GC.GetTotalAllocatedBytes(true);
        var cpu=Process.GetCurrentProcess().TotalProcessorTime;
'''
COUNTER_REPORT=r'''
            counters=new {
                passes=4,frequency=Stopwatch.Frequency,resetTicks,projectionTicks,reductionTicks,mergeTicks,
                active,steps=workers.Select(w=>w.GapSteps).ToArray(),
                reads=workers.Select(w=>w.GapReads).ToArray(),
                caught=workers.Select(w=>w.GapCaught).ToArray(),
                cpu_s=(Process.GetCurrentProcess().TotalProcessorTime-cpu).TotalSeconds,
                allocated=GC.GetTotalAllocatedBytes(true)-bytes,
                collections=new[]{GC.CollectionCount(0)-gc0,GC.CollectionCount(1)-gc1,GC.CollectionCount(2)-gc2}
            },
'''


def counters(cs):
    runtime=cs/'Runtime.cs'
    emit=cs/'ScheduledEmitter.cs'
    timing=cs/'Timing.cs'
    change(runtime,'    protected int PolicyRow;', '    protected int PolicyRow;\n    public long GapSteps,GapReads,GapCaught;')
    change(emit,'activeMonth = {{month}};', 'activeMonth = {{month}}; GapSteps++;')
    change(emit,'{ deferredFailure = ex; }','{ GapCaught++; deferredFailure = ex; }')
    change(emit,'{ ordinalErrors{{id}}[index] = ex; }','{ GapCaught++; ordinalErrors{{id}}[index] = ex; }')
    change(emit,'deferredFailure ??= {{Slot','GapReads++; deferredFailure ??= {{Slot')
    change(timing,'        double Pass()',COUNTER_DECLARATIONS+'        double Pass()')
    change(timing,'w.Reset(r);','long t0=Stopwatch.GetTimestamp(); w.Reset(r);')
    change(timing,'if(w.Run(','''long t1=Stopwatch.GetTimestamp();
                    if(w.Run(''')
    change(timing,'if (shortReduction)','long t2=Stopwatch.GetTimestamp(); if (shortReduction)')
    change(timing,'                    }\n                }\n            }\n            if(threads==1)', '''                    }
                    long t3=Stopwatch.GetTimestamp();
                    resetTicks[j]+=t1-t0;
                    projectionTicks[j]+=t2-t1;
                    reductionTicks[j]+=t3-t2;
                    active[j]+=w.ProjectionLength();
                }
            }
            if(threads==1)''')
    change(timing,'for(int j=1;j<threads;j++)','long t4=Stopwatch.GetTimestamp(); for(int j=1;j<threads;j++)')
    change(timing,'return clock.Elapsed.TotalSeconds;', 'mergeTicks+=Stopwatch.GetTimestamp()-t4; return clock.Elapsed.TotalSeconds;')
    change(timing,'runs_s=seconds,',COUNTER_REPORT+'runs_s=seconds,')


def modify(cs,variant):
    if variant not in VARIANTS:
        raise ValueError(variant)
    emit=cs/'ScheduledEmitter.cs'
    timing=cs/'Timing.cs'
    # Capture settings in the child that ran the workload. Keep disassembly
    # and dynamic counters out of the elapsed-time comparisons.
    change(timing,'server_gc=System.Runtime.GCSettings.IsServerGC,short_reduction=shortReduction,','''server_gc=System.Runtime.GCSettings.IsServerGC,
            settings=new[]{"DOTNET_gcServer","DOTNET_TieredCompilation","DOTNET_TieredPGO",
                         "DOTNET_TC_QuickJitForLoops","CS_GAP_VARIANT","DOTNET_JitDisasm","DOTNET_JitStdOutFile"}
                         .ToDictionary(k=>k,k=>Environment.GetEnvironmentVariable(k)),
            vector_width=System.Numerics.Vector<double>.Count,
            vector_accelerated=System.Numerics.Vector.IsHardwareAccelerated,short_reduction=shortReduction,''')
    if variant=='short':
        change(timing,'Environment.GetEnvironmentVariable("CS_REDUCTION")=="short"','true')
    if variant=='vector':
        change(timing,'for(int i=0;i<length;i++) total[i]+=values[i];',VECTOR_REDUCTION)
    if variant.startswith('fused'):
        # Shipped rows start at zero. Timed runs use a fresh per-thread sum.
        # Each active output is visited once in policy order for that entry.
        change(emit,'{column} = {value};','{column} {(i < continuous ? "+=" : "=")} {value};')
        start=timing.read_text().index('                    if (!shortReduction)')
        end=timing.read_text().index('\n                }\n            }',start)
        change(timing,timing.read_text()[start:end],
               '                    if(w.Run(book.Months,total,diag[j])!=ids[r]) throw new InvalidDataException("ID");')
    if variant=='shallow':
        line='        source.AppendLine(phase is { History: 0, Table: false }'
        change(emit,line,SHALLOW+line)
        line='        phase.Table ? $"{storage}{phase.Id}[{month}]" :'
        change(emit,line,'''        phase is { History: 1, Table: false } ? $"{storage}{phase.Id}At({month})" :
'''+line)
    if variant=='outline':
        text=emit.read_text()
        start=text.index('            string guard = phase.Guard.Length > 0')
        end=text.index('\n        }\n        for (int i = 0; i < outputs.Length;',start)
        change(emit,text[start:end],OUTLINE)
        line='        var formula = (MethodDeclarationSyntax)phase.Formula!;'
        change(emit,line,OUTLINE_METHOD+'\n'+line)
    if variant.endswith('pow'):
        shutil.copyfile(STUDY/'gpu-pilot/backends/dotnet/src/R.cs',cs/'GapR.cs')
        with (cs/'Runtime.cs').open('a') as stream:
            stream.write(POWER_SLOT)
        line='        Directory.CreateDirectory(folder);'
        change(cs/'Compiler.cs',line,POWER_BIND+'\n'+line)
        change(timing,'using var image=OpenVerified(path);','GapPower.Check(); using var image=OpenVerified(path);')
    if variant=='counters':
        counters(cs)
    if variant=='jit':
        change(timing,'var warmup_s=Pass();','''var warmup_s=Pass();
        var methods=workers[0].GetType().GetMethods(System.Reflection.BindingFlags.Instance |
            System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic);
        var il=methods.Where(m=>m.Name is "Run" or "Reset" or "Step0" or "Read0" or "ProjectionLength")
                      .Select(m=>new {m.Name,bytes=m.GetMethodBody()?.GetILAsByteArray()});
        File.WriteAllText(output+".il.json",Json(il));''')
