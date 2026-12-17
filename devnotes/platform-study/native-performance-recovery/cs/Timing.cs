using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text.Json;
using static NativeStudy.Compiler;
namespace NativeStudy;

public sealed partial class InputBook
{
    // Toolkit ModelInputs.ForBook expands arrays on the policy axis before
    // recursive projection. Keep the original book for independent checks.
    internal InputBook ForPilot(int n)
    {
        var map=Enumerable.Range(0,n).Select(i=>i%Policies).ToArray();
        var result=new InputBook {Policies=n, Months=Months, TimingPolicies=TimingPolicies,
            Quantities=Quantities, Calls=Calls,
            PolicyMetadata=map.Select(i=>PolicyMetadata[i]).ToArray()};
        foreach(var entry in assumptions) result.assumptions.Add(entry.Key,entry.Value);
        foreach(var (name,value) in data)
            result.data.Add(name,value switch {
                Table<long> t when t.Size(0)==Policies => Expand(t),
                Table<double> t when t.Size(0)==Policies => Expand(t),
                _ => value
            });
        return result;

        Table<T> Expand<T>(Table<T> source)
        {
            int width=source.Stride(0);
            var expanded=new T[checked(n*width)];
            for(int i=0;i<n;i++)
                source.Values.Slice(map[i]*width,width).CopyTo(expanded.AsSpan(i*width,width));
            var shape=new List<int>{n};
            for(int axis=1;width>1;axis++)
            {
                shape.Add(source.Size(axis));
                width=source.Stride(axis);
            }
            return new Table<T>(expanded,shape.ToArray());
        }
    }
}

static class Timing
{
    // Read optional counters outside every timed region.
    public static object? Handover(object worker)
    {
        object? Read(string field) => worker.GetType().GetField(field)?.GetValue(worker);
        if (Read("HandoverRuns") is not long runs) return null;
        return new { runs, fallbacks=Read("HandoverFallbacks"), ticks=Read("HandoverFallbackTicks"),
                     reason=Read("HandoverReason") };
    }

    public static int Run(string data,string root,string[] args)
    {
        string label=args[0],mode=args[1],output=args[4];
        int n=int.Parse(args[2]),threads=int.Parse(args[3]);
        if(threads<1||threads>Environment.ProcessorCount||n<threads) throw new ArgumentOutOfRangeException();
        string name=label switch {"base-2" or "base22-2"=>"base","amount2-2" or "amount2short-2"=>"amount2", "new1-2" => "new1", "new2-2" => "new2", _=>label};
        string report=label is "base22-2" or "amount2-2"?"benchmark22":"benchmark";
        string variant = $"{name}-{report}";
        string? cache = Environment.GetEnvironmentVariable("CS_CACHE");
        if(cache is "sparse" or "mono" or "legacy" or "column") variant += "-"+cache;
        string path=$"{root}/artifacts/{mode}/{variant}";
        using var image=OpenVerified(path);
        using var contract=JsonDocument.Parse(File.ReadAllText(path+"/contract.json"));
        var schema=contract.RootElement;
        string model=schema.GetProperty("model").GetString()!;
        var book=InputBook.Load($"{data}/books/{model}",$"{data}/{model}.json");
        int discrete=schema.GetProperty("labels").GetArrayLength()*book.Months;
        int full=(book.Quantities.Length+schema.GetProperty("extra").GetArrayLength())*book.Months;
        if(Environment.GetEnvironmentVariable("CS_PILOT_REPLAY")=="1")
        {
            if(discrete!=0 || mode is not ("cpu" or "recursive"))
                throw new InvalidDataException("Pilot replay requires a benchmark report");
            return Replay(image,book,mode,n,threads,full,output,path,label);
        }
        int length=full;
        var workers=Enumerable.Range(0,threads).Select(i=>image.Create(book)).ToArray();
        var rows=workers.Select(w=>new double[full]).ToArray();
        var diag=workers.Select(w=>new long[discrete]).ToArray();
        var sums=workers.Select(w=>new double[length]).ToArray();
        var ids=book.Table<long>("point_id");
        bool activeVector=Environment.GetEnvironmentVariable("CS_REDUCTION")=="active-vector";
        bool shortReduction=Environment.GetEnvironmentVariable("CS_REDUCTION")=="short" || activeVector;
        double Pass()
        {
            var clock=Stopwatch.StartNew();
            void Chunk(int j)
            {
                var w=workers[j];
                var values=rows[j];
                var total=sums[j];
                Array.Clear(total);
                for(int p=n*j/threads;p<n*(j+1)/threads;p++)
                {
                    int r=p%book.Policies;
                    w.Reset(r);
                    if (!shortReduction) Array.Clear(values);
                    if(w.Run(book.Months,values,diag[j])!=ids[r]) throw new InvalidDataException("ID");
                    if (shortReduction)
                    {
                        int projected=checked((int)w.ProjectionLength());
                        if (projected<0 || projected>book.Months)
                            throw new InvalidDataException("Invalid reduction horizon");
                        // The policy has finished, including any checked replay.
                        // Each lane adds one independent month of this policy.
                        // Never read stale padding left by a longer previous row.
                        for (int c=0;c<full/book.Months;c++)
                        {
                            int i=c*book.Months;
                            int end=i+projected;
                            if (activeVector)
                            {
                                int stride=System.Numerics.Vector<double>.Count;
                                for (;i<=end-stride;i+=stride)
                                {
                                    var acc=new System.Numerics.Vector<double>(total,i);
                                    (acc+new System.Numerics.Vector<double>(values,i)).CopyTo(total,i);
                                }
                            }
                            for (;i<end;i++) total[i]+=values[i];
                        }
                    }
                    else
                    {
                        for(int i=0;i<length;i++) total[i]+=values[i];
                    }
                }
            }
            if(threads==1) Chunk(0);
            else Parallel.For(0,threads,new ParallelOptions{MaxDegreeOfParallelism=threads},Chunk);
            for(int j=1;j<threads;j++)
                for(int i=0;i<length;i++) sums[0][i]+=sums[j][i];
            return clock.Elapsed.TotalSeconds;
        }
        var warmup_s=Pass();
        var seconds=Enumerable.Range(0, mode=="recursive"?3:1).Select(_=>Pass()).ToArray();
        if(!sums[0].All(double.IsFinite)) throw new InvalidDataException("nonfinite");
        var packed=MemoryMarshal.AsBytes(sums[0].AsSpan()).ToArray();
        File.WriteAllBytes(output,packed);
        Console.WriteLine(Json(new{handover=workers.Select(Handover).ToArray(),runs_s=seconds,warm_run_s=seconds.Min(),warmup_s,flags=0,
            image=Hash(File.ReadAllBytes(path+"/Policy.dll")),plan=Hash(File.ReadAllBytes(path+"/plan.json")),
            server_gc=System.Runtime.GCSettings.IsServerGC,short_reduction=shortReduction,active_vector=activeVector,label,mode,n,threads,
            mvid=workers[0].GetType().Module.ModuleVersionId,output=Hash(packed),columns=full/book.Months,full,length,discrete}));
        return 0;
    }

    delegate long Accumulate(int months,Span<double> totals);
    static Accumulate Bind(PolicyProjection worker) =>
        (worker.GetType().GetMethod("RunPilot") ?? throw new InvalidDataException("No pilot entry"))
        .CreateDelegate<Accumulate>(worker);

    // Called by the staged verification host only. Check both the layout and
    // the additive contract, with a nonzero seed to catch accidental stores.
    internal static void VerifyPilot(Compiled image,InputBook book,string mode,int columns,double[] values,long[] ids)
    {
        var worker=image.Create(book);
        var add=Bind(worker);
        int months=book.Months, length=checked(months*columns);
        var totals=new double[length];
        foreach(double seed in new[]{0.0,1.0})
        for(int p=0;p<book.Policies;p++)
        {
            Array.Fill(totals,seed);
            worker.Reset(p);
            if(add(months,totals)!=ids[p]) throw new InvalidDataException("Pilot ID");
            for(int q=0;q<columns;q++)
                for(int t=0;t<months;t++)
                {
                    int k=mode=="cpu"?t*columns+q:q*months+t;
                    if(totals[k]!=seed+values[p*length+q*months+t])
                        throw new InvalidDataException($"Pilot total differs at row {p}, quantity {q}, month {t}");
                }
        }
    }

    // Replay the deterministic control partitions. Each invocation allocates
    // a fresh model, partial sums and (except single-worker CPU) OS threads.
    static int Replay(Compiled image,InputBook source,string mode,int n,int threads,int full,
                      string output,string path,string label)
    {
        bool recursive=mode=="recursive";
        var book=recursive?source.ForPilot(n):source;
        var ids=book.Table<long>("point_id");
        int months=book.Months, columns=full/months;
        var runs=new long[threads];
        var workers=new PolicyProjection[threads];

        double[] Compute()
        {
            bool single=!recursive && threads==1;
            var partial=new double[threads][];
            var all=recursive?new double[full]:null;
            Exception? error=null;
            void Worker(int slot)
            {
                try
                {
                    // Compiled.Create lazily initializes its AssemblyLoadContext.
                    PolicyProjection worker;
                    lock(image) worker=image.Create(book);
                    workers[slot]=worker;
                    var add=Bind(worker);
                    var totals=partial[slot]=new double[full];
                    int start=(int)((long)n*slot/threads), end=(int)((long)n*(slot+1)/threads);
                    for(int i=start;i<end;i++)
                    {
                        int row=recursive?i:i%book.Policies;
                        worker.Reset(row);
                        if(add(months,totals)!=ids[row]) throw new InvalidDataException("Pilot ID");
                    }
                }
                catch(Exception ex) { Interlocked.CompareExchange(ref error,ex,null); }
            }
            if(single) Worker(0);
            else
            {
                var team=new Thread[threads];
                for(int j=0;j<threads;j++)
                {
                    int slot=j;
                    team[j]=recursive?new Thread(()=>Worker(slot),512<<20):new Thread(()=>Worker(slot));
                    if(!recursive) team[j].Start();
                }
                if(recursive) foreach(var thread in team) thread.Start();
                foreach(var thread in team) thread.Join();
            }
            if(error!=null) throw new InvalidOperationException("Pilot worker failed",error);
            if(single) all=partial[0];
            else
            {
                all??=new double[full];
                foreach(var part in partial)
                    for(int k=0;k<full;k++) all[k]+=part[k];
            }
            if(recursive) return all;
            var result=new double[full];
            for(int t=0;t<months;t++)
                for(int q=0;q<columns;q++) result[q*months+t]=all[t*columns+q];
            return result;
        }

        void CheckWorkers()
        {
            if(recursive) return;
            for(int slot=0;slot<threads;slot++)
            {
                var worker=workers[slot];
                object? Field(string name)=>worker.GetType().GetField(name)?.GetValue(worker);
                long count=(long)n*(slot+1)/threads-(long)n*slot/threads;
                if(Field("HandoverRuns") is not long actual || actual!=count ||
                   Field("HandoverFallbacks") is not long fallback || fallback!=0)
                    throw new InvalidDataException("Pilot did not run the full CPU schedule");
                runs[slot]+=actual;
            }
        }

        var clock=Stopwatch.StartNew();
        var reference=Compute();
        double warmup_s=clock.Elapsed.TotalSeconds;
        CheckWorkers();
        if(!reference.All(double.IsFinite)) throw new InvalidDataException("nonfinite");
        var seconds=new double[3];
        var result=reference;
        if(recursive) GC.GetTotalAllocatedBytes(true);
        for(int i=0;i<seconds.Length;i++)
        {
            clock.Restart();
            result=Compute();
            seconds[i]=clock.Elapsed.TotalSeconds;
            CheckWorkers();
            if(!result.AsSpan().SequenceEqual(reference)) throw new InvalidDataException("unstable pass");
        }
        var packed=MemoryMarshal.AsBytes(result.AsSpan()).ToArray();
        File.WriteAllBytes(output, packed);
        Console.WriteLine(Json(new{driver="pilot-replay",mode,label,n,threads,columns,full,length=full,discrete=0,
            handover=recursive?null:runs.Select(count=>new {runs=count,fallbacks=0}).ToArray(),
            runs_s = seconds,warm_run_s=seconds.Min(),warmup_s,flags=0,
            server_gc=System.Runtime.GCSettings.IsServerGC,short_reduction=false,active_vector=false,
            reduction=recursive?"quantity-major":"month-major",book_rows=book.Policies,
            image=Hash(File.ReadAllBytes(path+"/Policy.dll")),plan=Hash(File.ReadAllBytes(path+"/plan.json")),
            mvid=workers[0].GetType().Module.ModuleVersionId,output=Hash(packed)}));
        return 0;
    }
}
