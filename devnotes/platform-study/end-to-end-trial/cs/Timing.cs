using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text.Json;
using static NativeStudy.Compiler;
namespace NativeStudy;

static class Timing
{
    public static int Run(string data,string root,string[] args)
    {
        string label=args[0],mode=args[1],output=args[4];
        int n=int.Parse(args[2]),threads=int.Parse(args[3]);
        if(threads<1||threads>Environment.ProcessorCount||n<threads) throw new ArgumentOutOfRangeException();
        string name=label switch {"base-2"=>"base","amount2-2" or "amount2short-2"=>"amount2",_=>label};
        string model=name.Contains('-')?name.Split('-')[0]:"va";
        string path=$"{root}/artifacts/{mode}/{name}";
        var bytes=File.ReadAllBytes(path+"/Policy.dll");
        using var image=new Compiled(bytes);
        var book=InputBook.Load($"{data}/books/{model}",$"{data}/{model}.json");
        using var contract=JsonDocument.Parse(File.ReadAllText(data+"/contract.json"));
        int discrete=contract.RootElement.GetProperty("discrete").GetProperty(model).GetArrayLength()*book.Months;
        int full=(book.Quantities.Length+(model=="va"?2:0))*book.Months;
        int length=(book.Quantities.Length+(label=="amount2-2"?2:0))*book.Months;
        var workers=Enumerable.Range(0,threads).Select(i=>image.Create(book)).ToArray();
        var rows=workers.Select(w=>new double[full]).ToArray();
        var diag=workers.Select(w=>new long[discrete]).ToArray();
        var sums=workers.Select(w=>new double[length]).ToArray();
        var ids=book.Table<long>("point_id");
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
                    Array.Clear(values);
                    if(w.Run(book.Months,values,diag[j])!=ids[r]) throw new InvalidDataException("ID");
                    for(int i=0;i<length;i++) total[i]+=values[i];
                }
            }
            if(threads==1) Chunk(0);
            else Parallel.For(0,threads,new ParallelOptions{MaxDegreeOfParallelism=threads},Chunk);
            for(int j=1;j<threads;j++)
                for(int i=0;i<length;i++) sums[0][i]+=sums[j][i];
            return clock.Elapsed.TotalSeconds;
        }
        var warmup_s=Pass();
        var seconds=Pass();
        if(!sums[0].All(double.IsFinite)) throw new InvalidDataException("nonfinite");
        var packed=MemoryMarshal.AsBytes(sums[0].AsSpan()).ToArray();
        File.WriteAllBytes(output,packed);
        Console.WriteLine(Json(new{runs_s=new[]{seconds},warmup_s,flags=0,image=Hash(bytes),label,mode,n,threads,
            mvid=workers[0].GetType().Module.ModuleVersionId,output=Hash(packed),full,length,discrete}));
        return 0;
    }
}
