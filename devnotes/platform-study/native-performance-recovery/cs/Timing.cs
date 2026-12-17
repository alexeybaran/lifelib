using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text.Json;
using static NativeStudy.Compiler;
namespace NativeStudy;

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
}
