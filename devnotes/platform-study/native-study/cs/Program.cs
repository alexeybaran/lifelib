using System.Diagnostics;
using System.Text.Json;
using System.Runtime;
using NativeStudy;

if (args is ["pilot-compile", var generator, var schedule, var runtime, var output])
{
    try { PilotCompiler.Compile(generator, schedule, runtime, output); return 0; }
    catch (Exception error) { Console.Error.WriteLine(error.GetBaseException()); return 1; }
}

if (args.Length != 1)
{
    Console.Error.WriteLine("Expected a JSON request on stdin with the requested action as the argument.");
    return 2;
}

try
{
    var request = JsonSerializer.Deserialize<Request>(Console.ReadLine() ?? "", new JsonSerializerOptions {
        PropertyNameCaseInsensitive = true,
    }) ?? throw new ArgumentException("Invalid request");
    if (args[0] == "session")
    {
        Interactive(request);
        return 0;
    }
    long begin = Stopwatch.GetTimestamp();
    InputBook book = InputBook.Load(request.Inputs, request.Supplement);
    double dataSeconds = Stopwatch.GetElapsedTime(begin).TotalSeconds;
    CompilationResult? compiled = null;
    InputBook? calibration = (request.Mode is "static" or "fast") && request.ProbeInputs is not null
        ? InputBook.Load(request.ProbeInputs, request.ProbeSupplement) : null;
    byte[] image = args[0] == "artifact" ? File.ReadAllBytes(request.Artifact!)
        : (compiled = ModelCompiler.Compile(File.ReadAllText(request.Source!), IsNativeProjection(request.Mode) ? book : null,
                                            request.Mode is "static" or "fast", probeBook: calibration,
                                            fast: request.Mode == "fast", nativeRecursive: request.Mode == "native-recursive")).Image;
    if (compiled is not null) ReportBuild(compiled);
    if (args[0] == "build")
    {
        File.WriteAllBytes(request.Artifact!, image);
        return 0;
    }
    begin = Stopwatch.GetTimestamp();
    using var model = new ModelAssembly(image);
    if (args[0] == "artifact") Print(new { step = "artifact_load", bytes = image.Length,
        seconds = Stopwatch.GetElapsedTime(begin).TotalSeconds });
    Execute(request, book, model, dataSeconds);
    return 0;
}
catch (Exception error)
{
    Console.Error.WriteLine(error);
    return 1;
}

static void ReportBuild(CompilationResult result) => Print(new {
    step = "compile", result.Revision, result.Cells, result.FlowBlocks, result.AnalysisSeconds, result.GenerationSeconds,
    result.CompileSeconds, ArtifactBytes = result.Image.Length,
    Edges = result.Dependencies.GroupBy(d => d.MonthRelationship).ToDictionary(g => g.Key, g => g.Count()),
});

static void Print(object value) => Console.WriteLine(JsonSerializer.Serialize(value));
static bool IsNativeProjection(string mode) => mode is "loop" or "static" or "fast" or "native-recursive";

static void Execute(Request request, InputBook book, ModelAssembly model, double dataSeconds)
{
    int n = request.Book switch {
        "shipped" => book.Policies, "timing" => book.TimingPolicies, _ => int.Parse(request.Book)
    };
    bool shipped = request.Book == "shipped";
    int width = book.Months * book.Quantities.Length;
    Plan?[] templates = request.Mode == "replay" ? new Plan?[book.Policies] : [];
    var start = Stopwatch.GetTimestamp();
    var startJit = JitInfo.GetCompilationTime();
    var worker = model.Create(book);
    bool direct = IsNativeProjection(request.Mode);
    if (!direct) worker.ConfigureCache(book.Months, request.DenseCache);
    var (length, roots) = direct ? default : ModelRoots.Resolve(worker, book);
    if (request.Mode == "replay")
    {
        for (int i = 0; i < book.Policies; i++)
        {
            worker.Reset(i);
            templates[i] = worker.Record(length, roots!, book.Months);
        }
    }
    double planSeconds = Stopwatch.GetElapsedTime(start).TotalSeconds;
    double planCompileSeconds = (JitInfo.GetCompilationTime() - startJit).TotalSeconds;
    long fallbacks = 0, collisions = 0;

    double[] Project()
    {
        var values = new double[shipped ? n * width : width];
        var parts = Enumerable.Range(0, request.Workers).Select(_ => new double[width]).ToArray();
        Parallel.For(0, request.Workers, new ParallelOptions { MaxDegreeOfParallelism = request.Workers }, w =>
        {
            var policy = model.Create(book);
            policy.ConfigureCache(book.Months, request.Mode == "recursive" && request.DenseCache);
            double[] buffer = direct ? [] : new double[width];
            for (int i = w; i < n; i += request.Workers)
            {
                int row = i % book.Policies;
                policy.Reset(row);
                if (direct)
                {
                    Span<double> destination = shipped ? values.AsSpan(i * width, width) : parts[w];
                    policy.ProjectCompiled(book.Months, destination, accumulate: !shipped);
                    continue;
                }
                Array.Clear(buffer);
                if (templates.Length > 0 && templates[row] is { } template)
                {
                    try { policy.Replay(template, book.Months, buffer); }
                    catch (ReplanRequired)
                    {
                        Interlocked.Increment(ref fallbacks);
                        policy.Reset(row);
                        Array.Clear(buffer);
                        policy.Project(length, roots!, book.Months, buffer);
                    }
                }
                else policy.Project(length, roots!, book.Months, buffer);
                if (shipped) buffer.CopyTo(values.AsSpan(i * width, width));
                else
                    for (int k = 0; k < width; k++) parts[w][k] += buffer[k];
            }
            Interlocked.Add(ref collisions, policy.CollisionReads);
        });
        if (!shipped)
            foreach (var part in parts)
                for (int k = 0; k < width; k++) values[k] += part[k];
        return values;
    }

    start = Stopwatch.GetTimestamp();
    startJit = JitInfo.GetCompilationTime();
    var output = Project();
    double cold = Stopwatch.GetElapsedTime(start).TotalSeconds;
    double coldCompileSeconds = (JitInfo.GetCompilationTime() - startJit).TotalSeconds;
    var warm = new double[request.Reps];
    for (int i = 0; i < warm.Length; i++)
    {
        start = Stopwatch.GetTimestamp();
        Project();
        warm[i] = Stopwatch.GetElapsedTime(start).TotalSeconds;
    }
    using var file = File.Create(request.Output);
    file.Write(System.Runtime.InteropServices.MemoryMarshal.AsBytes(output.AsSpan()));
    Print(new { step = "run", Policies = n, request.Mode, request.Workers, DataSeconds = dataSeconds,
        PlanSeconds = planSeconds, PlanCompileSeconds = planCompileSeconds, ColdSeconds = cold, ColdCompileSeconds = coldCompileSeconds, WarmSeconds = warm,
        BestPoliciesPerSecond = n / warm.Min(), Fallbacks = fallbacks, CollisionReads = collisions,
        PeakRamBytes = Process.GetCurrentProcess().PeakWorkingSet64,
        MaxPlanSlots = templates.Length == 0 ? 0 : templates.Max(x => x?.Slots ?? 0),
        PlanSteps = templates.Sum(x => x?.Steps.Length ?? 0), PlanReads = templates.Sum(x => x?.Reads.Length ?? 0) });
}

static void Interactive(Request request)
{
    InputBook book = InputBook.Load(request.Inputs, request.Supplement);
    // Keep the opening revision and the last two edited revisions loaded in
    // this session. A revert can reuse its native JIT code and cached plans.
    bool direct = IsNativeProjection(request.Mode);
    var revisions = new Dictionary<string, Revision>();
    var plans = new Dictionary<int, Plan>();
    Revision Load(string text, Revision? previous)
    {
        if (revisions.TryGetValue(text, out var cached))
        {
            Print(new { step = "compile_cache_hit", cached.Compilation.Revision });
        }
        else
        {
            var compiled = ModelCompiler.Compile(text);
            var model = new ModelAssembly(compiled.Image);
            try { _ = model.Create(book); }
            catch { model.Dispose(); throw; }
            cached = new Revision(compiled, model, text);
            if (revisions.Count == 3)
            {
                var discard = revisions.Keys.Skip(1).First(k => revisions[k] != previous);
                revisions[discard].Dispose();
                revisions.Remove(discard);
            }
            revisions.Add(text, cached);
            ReportBuild(compiled);
        }
        if (previous is not null && (!previous.Compilation.Dependencies.SequenceEqual(cached.Compilation.Dependencies)
             || !previous.Compilation.Identifiers.SequenceEqual(cached.Compilation.Identifiers)))
            plans.Clear();
        return cached;
    }

    var current = Load(File.ReadAllText(request.Source!), null);
    var projection = current.Assembly.Create(book);
    string? line;
    while ((line = Console.ReadLine()) is not null)
    {
        try
        {
            using var json = JsonDocument.Parse(line);
            var command = json.RootElement;
            long start = Stopwatch.GetTimestamp();
            var startJit = JitInfo.GetCompilationTime();
            switch (command.GetProperty("command").GetString())
            {
                case "cell":
                    int row = command.GetProperty("policy").GetInt32();
                    if (row < 0 || row >= book.Policies) throw new ArgumentOutOfRangeException(nameof(row));
                    if (projection!.PolicyRow != row) projection.Reset(row);
                    int id = projection.Resolve(command.GetProperty("cell").GetString()!);
                    var keys = command.GetProperty("args").EnumerateArray().Select(e => e.GetInt32()).ToArray();
                    var key = new CellKey(id, keys.ElementAtOrDefault(0), keys.ElementAtOrDefault(1), keys.ElementAtOrDefault(2));
                    var value = projection.Query(key);
                    Print(new { step = "cell", value, seconds = Stopwatch.GetElapsedTime(start).TotalSeconds,
                        compile_s = (JitInfo.GetCompilationTime() - startJit).TotalSeconds });
                    break;
                case "series":
                    int policyRow = command.GetProperty("policy").GetInt32();
                    if ((uint)policyRow >= (uint)book.Policies) throw new ArgumentOutOfRangeException(nameof(policyRow));
                    if (projection.PolicyRow != policyRow) projection.Reset(policyRow);
                    int first = command.GetProperty("start").GetInt32();
                    int count = command.GetProperty("count").GetInt32();
                    if (first < 0 || count < 0 || first > book.Months - count) throw new ArgumentException("Invalid series interval");
                    int seriesId = projection.Resolve(command.GetProperty("cell").GetString()!);
                    var other = command.GetProperty("args").EnumerateArray().Select(e => e.GetInt32()).ToArray();
                    if (other.Length > 2) throw new ArgumentException("Expected up to two keys after the month");
                    var values = Enumerable.Range(first, count).Select(month => projection.Query(new CellKey(seriesId, month,
                        other.ElementAtOrDefault(0), other.ElementAtOrDefault(1)))).ToArray();
                    Print(new { step = "series", value = values, seconds = Stopwatch.GetElapsedTime(start).TotalSeconds });
                    break;
                case "inspect":
                    string name = command.GetProperty("cell").GetString()!;
                    var dependencies = current.Compilation.Dependencies.Where(edge => edge.Caller == name).ToArray();
                    Print(new { step = "inspect", edges = dependencies, flow_blocks_in_product = current.Compilation.FlowBlocks });
                    break;
                case "metadata":
                    Print(new { step = "metadata", value = book.PolicyMetadata[command.GetProperty("policy").GetInt32()] });
                    break;
                case "project":
                    Print(ProjectOne(command));
                    break;
                case "assumption":
                    book.SetAssumption(command.GetProperty("name").GetString()!, command.GetProperty("value"));
                    projection = current.Assembly.Create(book);
                    Print(new { step = "assumption", seconds = Stopwatch.GetElapsedTime(start).TotalSeconds });
                    break;
                case "reload":
                    current = Load(command.TryGetProperty("source", out var source) ? source.GetString()! : File.ReadAllText(request.Source!), current);
                    projection = current.Assembly.Create(book);
                    Print(new { step = "reload", seconds = Stopwatch.GetElapsedTime(start).TotalSeconds });
                    break;
                default: throw new ArgumentException("Unknown session command");
            }
        }
        catch (Exception error) { Print(new { error = error.GetBaseException().Message }); }
    }
    foreach (var revision in revisions.Values) revision.Dispose();

    object ProjectOne(JsonElement command)
    {
        int row = command.GetProperty("policy").GetInt32();
        if (row < 0 || row >= book.Policies) throw new ArgumentOutOfRangeException(nameof(row));
        long start = Stopwatch.GetTimestamp();
        var startJit = JitInfo.GetCompilationTime();
        if (direct)
        {
            bool cached = current.Optimised is not null;
            double lowering = 0;
            if (!cached)
            {
                long buildStart = Stopwatch.GetTimestamp();
                current.Optimised = new ModelAssembly(ModelCompiler.Compile(current.Source, book,
                    request.Mode is "static" or "fast", reportSchedule: false,
                    fast: request.Mode == "fast", nativeRecursive: request.Mode == "native-recursive").Image);
                lowering = Stopwatch.GetElapsedTime(buildStart).TotalSeconds;
            }
            var directPolicy = current.Optimised!.Create(book);
            directPolicy.Reset(row);
            int index = Array.IndexOf(book.Quantities, command.GetProperty("cell").GetString());
            int time = command.GetProperty("month").GetInt32();
            if (index < 0 || (uint)time >= (uint)book.Months) throw new ArgumentException("Unknown output or month");
            var result = new double[book.Months * book.Quantities.Length];
            directPolicy.ProjectCompiled(book.Months, result);
            return new { step = "project", value = result[index * book.Months + time], plan_reused = cached,
                plan_s = lowering, replan = false, compile_s = (JitInfo.GetCompilationTime() - startJit).TotalSeconds,
                seconds = Stopwatch.GetElapsedTime(start).TotalSeconds };
        }
        var policy = current.Assembly.Create(book);
        policy.ConfigureCache(book.Months, request.DenseCache);
        policy.Reset(row);
        var (horizon, keys) = ModelRoots.Resolve(policy, book);
        var output = new double[book.Months * keys.Length];
        bool reused = plans.TryGetValue(row, out var plan);
        bool fallback = false;
        double planSeconds = 0;
        for (int attempt = 0; attempt < 2; attempt++)
        {
            if (plan is null)
            {
                long planning = Stopwatch.GetTimestamp();
                plans[row] = plan = policy.Record(horizon, keys, book.Months);
                planSeconds = Stopwatch.GetElapsedTime(planning).TotalSeconds;
                policy.Reset(row);
            }
            try { policy.Replay(plan, book.Months, output); break; }
            catch (Exception error) when (attempt == 0 && error is
                ReplanRequired or ArgumentException or ArithmeticException or InvalidOperationException or IndexOutOfRangeException)
            {
                // An assumption change may make a scheduled calculation unreachable.
                // A fresh recursive trace still reports errors on the active path.
                fallback = true;
                plans.Remove(row);
                plan = null;
                policy.Reset(row);
                Array.Clear(output);
            }
        }
        int number = Array.IndexOf(book.Quantities, command.GetProperty("cell").GetString());
        int month = command.GetProperty("month").GetInt32();
        if (number < 0 || (uint)month >= (uint)book.Months) throw new ArgumentException("Unknown output or month");
        return new { step = "project", value = output[number * book.Months + month], plan_reused = reused && !fallback,
            replan = fallback, plan_s = planSeconds, compile_s = (JitInfo.GetCompilationTime() - startJit).TotalSeconds,
            seconds = Stopwatch.GetElapsedTime(start).TotalSeconds };
    }
}

internal sealed record Request(string Inputs, string? Supplement, string Output, string? Source, string? Artifact,
                               string Book = "shipped", string Mode = "recursive", int Workers = 1, int Reps = 3, bool DenseCache = true, string? ProbeInputs = null, string? ProbeSupplement = null);

internal sealed record Revision(CompilationResult Compilation, ModelAssembly Assembly, string Source) : IDisposable
{
    public ModelAssembly? Optimised { get; set; }
    public void Dispose()
    {
        Optimised?.Dispose();
        Assembly.Dispose();
    }
}
