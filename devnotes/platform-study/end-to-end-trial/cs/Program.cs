using NativeStudy;
using System.Diagnostics;
using System.Text.Json;
using System.Runtime.InteropServices;
using static NativeStudy.Compiler;

string data=args[0],root=args[1];
var cases=args.Skip(2).ToArray();
if(cases.FirstOrDefault()=="timing") return Timing.Run(data,root,cases[1..]);
if(cases.Length==0) cases="base amount2 annual lag1 lag2 month1 month2 amount1 quarter quarterdoc credit withdrawal current guard preissue override restore fee h1 h2 myga-base myga-transfer ulsg-base".Split(' ');
using var contract=JsonDocument.Parse(File.ReadAllText(data+"/contract.json"));
var failures=0;
foreach(var name in cases)
{
    var model=name.Contains('-')?name.Split('-')[0]:"va";
    var revision=name.Split('-').Last();
    var labels=contract.RootElement.GetProperty("discrete").GetProperty(model).Deserialize<string[]>()!;
    string[] extra=model=="va"?["lapse_wd_factor","bonus_pp"]:[];
    int[] widths=name switch {"h2" or "annual" or "quarter" or "quarterdoc"=>[2,3],"credit"=>[2,3,4],_=>[2]};
    InputBook Data(int width)
    {
        string bookPath=width==2?model:revision=="h2"?"h2":width.ToString();
        var input=InputBook.Load($"{data}/books/{bookPath}",$"{data}/{model}.json");
        if(model=="va")
            foreach(var value in input.Table<long>("fund_sub_count").Values[1..])
                if(value is <1 or >4) throw new InvalidDataException($"fund_sub_count {value} outside supported domain 1..4");
        if(revision=="override") input.SetAssumption("phi_glwb_curr",JsonSerializer.SerializeToElement(.0135));
        return input;
    }
    foreach(string mode in new[]{"recursive","cpu"})
    {
        try {
            var clock=Stopwatch.StartNew();
            var folder=$"{root}/artifacts/{mode}/{name}";
            Directory.CreateDirectory(folder);
            var custom=$"{data}/edit-{name}.cs";
            var source=File.Exists(custom)?File.ReadAllText(custom):Models.Read(data,model,revision);
            File.WriteAllText($"{folder}/Source.cs",source);
            using var image=Compile(source,name+".cs",Data(2),extra,labels,mode=="recursive",folder);
            foreach(var width in widths)
            {
                string key=model=="va"?$"{name}-{width}":name;
                var dir=$"{root}/{mode}/{key}";
                var book=Data(width);
                var worker=image.Create(book);
                var start=clock.Elapsed.TotalSeconds;
                int cols=book.Quantities.Length+extra.Length;
                var values=new double[book.Policies*cols*book.Months];
                var discrete=new long[book.Policies*labels.Length*book.Months];
                var ids=new long[book.Policies];
                var flags=new long[book.Policies];
                for(int p=0;p<book.Policies;p++)
                {
                    worker.Reset(p);
                    ids[p]=worker.Run(book.Months,values.AsSpan(p*cols*book.Months,cols*book.Months),
                        discrete.AsSpan(p*labels.Length*book.Months,labels.Length*book.Months));
                    if(ids[p]!=book.Table<long>("point_id")[p]) throw new InvalidDataException("wrong ID");
                }
                var run=clock.Elapsed.TotalSeconds-start;
                if(!values.All(double.IsFinite)) throw new InvalidDataException("nonfinite");
                Directory.CreateDirectory(dir);
                string Save<T>(string file,T[] array) where T:unmanaged
                {
                    var bytes=MemoryMarshal.AsBytes(array.AsSpan()).ToArray();
                    File.WriteAllBytes($"{dir}/{file}.bin",bytes);
                    return Hash(bytes);
                }
                Console.WriteLine(Json(new{mode,key,method=worker.GetType().GetMethod("Run")!.ToString(),
                    mvid=worker.GetType().Module.ModuleVersionId,values=Save("values",values),discrete=Save("discrete",discrete),
                    ids=Save("ids",ids),flags=Save("flags",flags),run,wall=clock.Elapsed.TotalSeconds}));
            }
        }
        catch(Exception ex) { Console.WriteLine(Json(new{mode,name,error=ex.ToString()})); failures++; }
    }
}
return failures==0?0:1;
