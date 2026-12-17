// One isolated model per process, with immutable compiled revisions.
using System.Text;
using System.Text.Json;
using System.Globalization;
using System.Reflection;
using NativeStudy;
using static NativeStudy.Compiler;

string data = args[0], root = args[1];
var output = Console.Out;
Console.SetOut(Console.Error); // compiler diagnostics stay off the protocol
CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
var baseline = Models.Read(data, "va", "amount2");
InputBook Load() => InputBook.Load($"{data}/books/va", $"{data}/va.json");
var book = Load();
var ids = book.Table<long>("point_id").Values.ToArray();
int row = Array.IndexOf(ids, 6L);
int lag = 2;
double rate = .02;
string source = baseline;
Compiled Build(string text) => Compile(text, "va.cs", book, [], [], true, root + "/query", instrument:true);
var image = Build(source);
PolicyProjection Create(Compiled rev, InputBook dataset, int index)
{
    var model = rev.Create(dataset);
    model.Reset(index);
    return model;
}
var policy = Create(image, book, row);
double Call(PolicyProjection p, string cell, params object[] keys)
{
    var method = p.GetType().GetMethod(cell, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic)
        ?? throw new ArgumentException(cell);
    return Convert.ToDouble(method.Invoke(p, keys));
}
double[] Series(PolicyProjection p)
{
    var values = new double[book.Months];
    int length = checked((int)Call(p, "ProjLen"));
    for (long t = 0; t < length; ++t) values[t] = Call(p, "NetCf", t);
    return values;
}
void Edit(string op, JsonElement value)
{
    int nextLag = op == "lag" ? value.GetInt32() : lag;
    double nextRate = op == "rate" ? value.GetDouble() : rate;
    if (nextLag is < 1 or > 120 || !double.IsFinite(nextRate) || nextRate is < 0 or > 1)
        throw new ArgumentException("expected lag in 1..120 or rate in [0,1]");
    var nextBook = book;
    if (op == "assumption")
    {
        if (value.GetDouble() is < 0 or > 1) throw new ArgumentException("invalid assumption");
        nextBook = Load();
        nextBook.SetAssumption("phi_glwb_curr", value);
    }
    const string helper = "FeeByAmount(double x) => 0.02 * x;";
    const string guard = "month >= 2 ? FeeByAmount(Premiums(month - 2))";
    if (baseline.Split(helper).Length != 2 || baseline.Split(guard).Length != 2)
        throw new InvalidDataException("source drift");
    var text = baseline.Replace(helper, $"FeeByAmount(double x) => {nextRate:R} * x;")
                       .Replace(guard, $"month >= {nextLag} ? FeeByAmount(Premiums(month - {nextLag}))");
    var candidate = source == text ? image : Build(text);
    try
    {
        var next = Create(candidate, nextBook, row);
        if (!double.IsFinite(Call(next, "NetCf", 2L))) throw new ArithmeticException();
        if (candidate != image) image.Dispose();
        (image, source, book, policy, rate, lag) = (candidate, text, nextBook, next, nextRate, nextLag);
    }
    catch
    {
        if (candidate != image) candidate.Dispose();
        throw;
    }
}
string RevisionKey() => Hash(Encoding.UTF8.GetBytes(source + "\n" + book.Assumption<double>("phi_glwb_curr").ToString("R")));
while (Console.ReadLine() is string line)
{
    var reply = new Dictionary<string, object?> { ["session"] = Environment.ProcessId, ["error"] = null };
    try
    {
        using var request = JsonDocument.Parse(line);
        var req = request.RootElement;
        string op = req.GetProperty("op").GetString()!;
        switch (op)
        {
            case "query": break;
            case "lag": case "rate": case "assumption": Edit(op, req.GetProperty("value")); break;
            case "trace":
                var premium = Call(policy, "Premiums", 0L);
                reply["premium"] = premium;
                reply["fee"] = Call(policy, "FeeByAmount", premium);
                reply["expense"] = Call(policy, "Expenses", 2L);
                reply["sources"] = source.Split('\n').Where(l => l.Contains("FeeByAmount")).ToArray();
                break;
            case "series": reply["series"] = Series(policy); break;
            case "pause_portfolio":
            case "portfolio":
                var rows = new List<object[]>();
                for (int i = 0; i < ids.Length; i++)
                {
                    rows.Add(new object[]{ ids[i], Series(Create(image, book, i)) });
                    if (op == "pause_portfolio" && i == 0)
                    {
                        output.WriteLine(Json(new { session=Environment.ProcessId, revision=RevisionKey(), completed=1, pending=true }));
                        output.Flush();
                        if (Console.ReadLine() != "continue") throw new OperationCanceledException("cancelled");
                    }
                }
                reply["rows"] = rows;
                break;
            default: throw new ArgumentException(op);
        }
        reply["id"] = ids[row];
        reply["net"] = Call(policy, "NetCf", 2L);
        reply["hits"] = policy.CacheHits;
        reply["misses"] = policy.CacheMisses;
    }
    catch (Exception ex) { reply["error"] = ex.GetBaseException().Message; }
    reply["revision"] = RevisionKey();
    reply["peak_kib"] = System.Diagnostics.Process.GetCurrentProcess().PeakWorkingSet64 / 1024;
    output.WriteLine(Json(reply));
}
image.Dispose();
