using System.Diagnostics;
using System.Text.Json;
using NativeStudy;

var known = new Dictionary<string,double[]>();
foreach (string key in new[]{"month1","month2","override"})
{
    var a = new double[720];
    Buffer.BlockCopy(File.ReadAllBytes(Path.Combine(args[1],key)),0,a,0,720*8);
    known.Add(key,a);
}
var book=InputBook.Load("../../round2/va-inputs","../../native-study/fixtures/va.json");
ModelAssembly Load(string name) =>
    new ModelAssembly(ModelCompiler.Compile(File.ReadAllText(Path.Combine(args[0],name+".cs"))).Image);
int Check(PolicyProjection p,string name)
{
    p.Reset(5);
    int id=p.Resolve("net_cf");
    for(int t=0;t<720;++t)
    {
        double got=p.Query(new CellKey(id,t)), y=known[name][t];
        if(!double.IsFinite(got) || (y==0 && got!=0) || Math.Abs(got-y)>1e-6+1e-10*Math.Abs(y))
            throw new Exception($"{name} {t} {got} {y}");
    }
    return id;
}
for(int i=0;i<6;i++)
{
    book.SetAssumption("phi_glwb_curr",JsonSerializer.SerializeToElement(.0125));
    var timer=Stopwatch.StartNew();
    using var first=Load("month1");
    var p=first.Create(book);
    var id=Check(p,"month1");
    var warm=timer.Elapsed.TotalSeconds;
    for(int j=0;j<1000;++j)
        if(p.Query(new CellKey(id,2))!=known["month1"][2]) throw new Exception("query");
    var edit=timer.Elapsed.TotalSeconds;
    using var second=Load("month2");
    Check(second.Create(book),"month2");
    var live=timer.Elapsed.TotalSeconds;
    book.SetAssumption("phi_glwb_curr",JsonSerializer.SerializeToElement(.0135));
    Check(second.Create(book),"override");
    var end=timer.Elapsed.TotalSeconds;
    Console.WriteLine(JsonSerializer.Serialize(new{route="cs",i,load=warm,query=(edit-warm)/1000,
        edit=live-edit,assumption=end-live}));
}
