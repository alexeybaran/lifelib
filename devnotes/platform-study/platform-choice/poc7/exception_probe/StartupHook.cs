using System.Diagnostics;
using System.Runtime.ExceptionServices;
using System.Text.Json;

// Startup hook convention requires this exact global type and static method.
public static class StartupHook
{
    private static readonly object Gate = new();
    private static readonly Dictionary<string, long> Counts = new();
    private static readonly Dictionary<string, string> FirstSites = new();
    private static readonly Exception Marker = new();
    private static long control, nested, errors;
    [ThreadStatic] private static bool recording;

    public static void Initialize()
    {
        string? path = Environment.GetEnvironmentVariable("P7_FIRST_CHANCE");
        if (string.IsNullOrEmpty(path)) return;
        AppDomain.CurrentDomain.FirstChanceException += Count;
        AppDomain.CurrentDomain.ProcessExit += (_, _) => Save(path);
        // Positive control. This known throw is excluded from all application totals.
        try { throw Marker; }
        catch (Exception e) when (ReferenceEquals(e, Marker)) {}
    }

    private static void Count(object? sender, FirstChanceExceptionEventArgs args)
    {
        if (ReferenceEquals(args.Exception, Marker))
        {
            Interlocked.Increment(ref control);
            return;
        }
        if (recording)
        {
            Interlocked.Increment(ref nested);
            return;
        }
        recording = true;
        try
        {
            string key = args.Exception.GetType().FullName ?? "<unnamed>";
            bool sample;
            lock (Gate)
            {
                Counts.TryGetValue(key, out long n);
                Counts[key] = n + 1;
                sample = n == 0 && Counts.Count <= 16;
            }
            if (sample)
            {
                // Capture the active call chain once per type. Avoid messages and arguments.
                var methods = new StackTrace(1, false).GetFrames().Take(32).Select(f => {
                    var m = f.GetMethod();
                    return m?.DeclaringType?.FullName + "." + m?.Name;
                });
                var site = string.Join(" <- ", methods);
                lock (Gate) FirstSites[key] = site;
            }
        }
        catch { Interlocked.Increment(ref errors); }
        finally { recording = false; }
    }

    private static void Save(string path)
    {
        AppDomain.CurrentDomain.FirstChanceException -= Count;
        lock (Gate)
        {
            var summary = new {
                pid = Environment.ProcessId, positiveControl = control, total = Counts.Values.Sum(),
                counts = Counts, firstSites = FirstSites, nested, instrumentationErrors = errors
            };
            using var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write);
            JsonSerializer.Serialize(output, summary);
        }
    }
}
