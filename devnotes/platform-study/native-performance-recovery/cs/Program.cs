using NativeStudy;
using System.Diagnostics;
using System.Text.Json;
using System.Runtime.InteropServices;
using static NativeStudy.Compiler;

string data=args[0],root=args[1];
var cases=args.Skip(2).ToArray();
if(cases is ["--source", var product, var selectedRevision])
{
    if(product is not ("myga" or "va" or "ulsg")) throw new ArgumentException(product);
    Console.Write(Models.Read(data,product,selectedRevision));
    return 0;
}
if(cases.FirstOrDefault()=="timing") return Timing.Run(data,root,cases[1..]);
if(cases.FirstOrDefault()=="query") return Query.Run(data,root,cases[1..]);
string requested=Environment.GetEnvironmentVariable("CS_MODE") ?? "both";
string[] modes=requested switch { "both"=>["recursive", "cpu"], "recursive" or "cpu"=>[requested], _=>throw new ArgumentException(requested) };
string report=Environment.GetEnvironmentVariable("CS_REPORT") ?? "full";
if(report is not ("full" or "benchmark" or "benchmark22")) throw new ArgumentException(report);
string cache=Environment.GetEnvironmentVariable("CS_CACHE") ?? "dense";
if(cache is not ("dense" or "column" or "mono" or "sparse" or "legacy")) throw new ArgumentException(cache);
bool reuse=Environment.GetEnvironmentVariable("CS_REUSE")=="1";
string? overrideBook=Environment.GetEnvironmentVariable("CS_BOOK");
if(cases.Length==0) cases="base amount2 annual lag1 lag2 month1 month2 amount1 quarter quarterdoc credit withdrawal current guard preissue override restore fee h1 h2 myga-base myga-transfer ulsg-base".Split(' ');
using var contract=JsonDocument.Parse(File.ReadAllText(data+"/contract.json"));
var failures=0;
foreach(var name in cases)
{
    var model=name.StartsWith("myga-")?"myga":name.StartsWith("ulsg-")?"ulsg":"va";
    var revision=model=="va"?name.Replace('-', '_'):name.Split('-').Last();
    var labels=report=="full"?contract.RootElement.GetProperty("discrete").GetProperty(model).Deserialize<string[]>()!:[];
    string[] extra=model=="va" && report!="benchmark"?["lapse_wd_factor","bonus_pp"]:[];
    int[] widths=name switch {"h2" or "annual" or "quarter" or "quarterdoc"=>[2,3],"credit"=>[2,3,4],_=>[2]};
    if(Environment.GetEnvironmentVariable("CS_NATIVE_WIDTH") is string selectedWidth)
        widths=selectedWidth switch {"2"=>[2],"3"=>[3],"4"=>[4],_=>throw new ArgumentException(selectedWidth)};
    InputBook Data(int width)
    {
        string bookPath=width==2?model:revision=="h2"?"h2":width.ToString();
        var input=InputBook.Load(overrideBook is null ? $"{data}/books/{bookPath}" : $"{data}/books/override",$"{data}/{model}.json");
        if(model=="va")
            foreach(var value in input.Table<long>("fund_sub_count").Values[1..])
                if(value is <1 or >4) throw new InvalidDataException($"fund_sub_count {value} outside supported domain 1..4");
        if(revision=="override") input.SetAssumption("phi_glwb_curr",JsonSerializer.SerializeToElement(.0135));
        return input;
    }
    foreach(string mode in modes)
    {
        try {
            var clock=Stopwatch.StartNew();
            string variant=report=="full"?name:$"{name}-{report}";
            if(cache!="dense") variant += "-"+cache;
            var folder=$"{root}/artifacts/{mode}/{variant}";
            Directory.CreateDirectory(folder);
            var custom=$"{data}/edit-{name}.cs";
            var source=File.Exists(custom)?File.ReadAllText(custom):Models.Read(data,model,revision);
            string sourceHash=Hash(System.Text.Encoding.UTF8.GetBytes(source));
            using var image = reuse ? OpenVerified(folder, sourceHash) :
                Compile(source,name+".cs",Data(2),extra,labels,mode=="recursive",folder,cache:cache);
            if (!reuse)
            {
                File.WriteAllText($"{folder}/Source.cs",source);
                File.WriteAllText($"{folder}/contract.json",Json(new { model, report, extra, labels }));
                File.WriteAllText($"{folder}/identity.json", Json(new {
                    source=sourceHash, plan=Hash(File.ReadAllBytes($"{folder}/plan.json")),
                    image=Hash(File.ReadAllBytes($"{folder}/Policy.dll")),
                    formulas=Hash(File.ReadAllBytes($"{folder}/Formulas.cs")), generated=Hash(File.ReadAllBytes($"{folder}/Generated.cs"))
                }));
            }
            foreach(var width in widths)
            {
                string key=model=="va"?$"{name}-{width}":name;
                var dir=$"{root}/{mode}/{key}{(report=="full"?"":"-"+report)}";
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
                Console.WriteLine(Json(new{mode,key,handover=Timing.Handover(worker),method=worker.GetType().GetMethod("Run")!.ToString(),
                    mvid=worker.GetType().Module.ModuleVersionId,source=sourceHash,
                    plan=Hash(File.ReadAllBytes($"{folder}/plan.json")),image=Hash(File.ReadAllBytes($"{folder}/Policy.dll")),
                    formulas=Hash(File.ReadAllBytes($"{folder}/Formulas.cs")),generated=Hash(File.ReadAllBytes($"{folder}/Generated.cs")),values=Save("values",values),discrete=Save("discrete",discrete),
                    ids=Save("ids",ids),flags=Save("flags",flags),run,wall=clock.Elapsed.TotalSeconds}));
            }
        }
        catch(Exception ex) { Console.WriteLine(Json(new{mode,name,error=ex.ToString()})); failures++; }
    }
}
return failures==0?0:1;
