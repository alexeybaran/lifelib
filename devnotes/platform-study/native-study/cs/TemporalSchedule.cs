namespace NativeStudy;

public sealed record MonthInstance(CellKey Key, int Delay, int History, int Tail, bool CarriesState);

// Probe invocations give evidence for finite stage keys and data-dependent
// offsets. The generated kernel consumes only the merged relative graph.
public sealed class TemporalSchedule
{
    public required MonthInstance[] Order { get; init; }
    public required int[] OutputDelays { get; init; }
    public int Flush => Order.Max(cell => cell.Delay + cell.Tail);

    public static TemporalSchedule Discover(PolicyProjection model, InputBook book, IReadOnlySet<int> monthly)
    {
        var tails = new Dictionary<CellKey, int>();
        var edges = new Dictionary<(CellKey Reader, CellKey Target), (int Min, int Max)>();
        var (length, roots) = ModelRoots.Resolve(model, book);
        model.ConfigureCache(book.Months, true);

        for (int row = 0; row < book.Policies; row++)
        {
            model.Reset(row);
            Plan trace = model.Record(length, roots, book.Months);
            var byKey = trace.Steps.ToDictionary(x => x.Key);
            var expandedKeyed = new HashSet<CellKey>();
            foreach (var step in trace.Steps)
            {
                if (!monthly.Contains(step.Key.Cell)) continue;
                CellKey instance = step.Key with { A = 0 };
                int tail = Math.Max(0, step.Key.A - trace.Horizon + 1);
                tails[instance] = Math.Max(tails.GetValueOrDefault(instance), tail);
                Collect(step, instance, step.Key.A);
            }

            void Collect(FormulaStep step, CellKey reader, int month)
            {
                for (int r = step.ReadStart; r < step.ReadEnd; r++)
                {
                    var key = trace.Reads[r].Key;
                    if (monthly.Contains(key.Cell))
                    {
                        var pair = (reader, key with { A = 0 });
                        int delta = key.A - month;
                        var prior = edges.GetValueOrDefault(pair, (delta, delta));
                        edges[pair] = (Math.Min(prior.Item1, delta), Math.Max(prior.Item2, delta));
                    }
                    else if (expandedKeyed.Add(key)) Collect(byKey[key], reader, month);
                }
            }
        }

        var delays = tails.Keys.ToDictionary(instance => instance, _ => 0);
        for (int pass = 0;; pass++)
        {
            bool changed = false;
            foreach (var (arc, offset) in edges)
            {
                int delay = delays[arc.Target] + offset.Max;
                if (delay <= delays[arc.Reader]) continue;
                delays[arc.Reader] = delay;
                changed = true;
            }
            if (!changed) break;
            if (pass >= tails.Count) throw new InvalidOperationException("Probe shapes have a positive temporal cycle");
        }

        var references = edges.Keys.GroupBy(x => x.Reader).ToDictionary(g => g.Key, g => g.Select(x => x.Target).ToArray());
        bool IsState(CellKey instance)
        {
            var seen = new HashSet<CellKey>();
            return Reaches(instance);
            bool Reaches(CellKey node) => seen.Add(node) && references.TryGetValue(node, out var dependencies) &&
                dependencies.Any(target => target == instance || Reaches(target));
        }
        var before = tails.Keys.ToDictionary(instance => instance, _ => new List<CellKey>());
        var depth = tails.Keys.ToDictionary(instance => instance, _ => 0);
        foreach (var (arc, offset) in edges)
        {
            int difference = delays[arc.Reader] - delays[arc.Target];
            if (difference == offset.Max) before[arc.Reader].Add(arc.Target);
            depth[arc.Target] = Math.Max(depth[arc.Target], difference - offset.Min);
        }
        var active = new HashSet<CellKey>();
        var ready = new HashSet<CellKey>();
        var order = new List<MonthInstance>(tails.Count);
        foreach (var instance in tails.Keys) Visit(instance);
        return new() { Order = order.ToArray(), OutputDelays = roots.Select(root => delays.GetValueOrDefault(root)).ToArray() };

        void Visit(CellKey instance)
        {
            if (ready.Contains(instance)) return;
            if (!active.Add(instance)) throw new InvalidOperationException($"Probe shapes disagree on same-month order at {instance}");
            foreach (var target in before[instance]) Visit(target);
            active.Remove(instance);
            ready.Add(instance);
            order.Add(new(instance, delays[instance], depth[instance], tails[instance], IsState(instance)));
        }
    }
}

public static class ModelRoots
{
    public static (CellKey Length, CellKey[] Roots) Resolve(PolicyProjection model, InputBook book)
    {
        var roots = book.Quantities.Select(q => {
            var call = book.Calls[q];
            return new CellKey(model.Resolve(call.Cell), B: (int)call.Arguments.ElementAtOrDefault(0),
                C: (int)call.Arguments.ElementAtOrDefault(1));
        }).ToArray();
        return (new CellKey(model.Resolve("proj_len")), roots);
    }
}
