using System.Text;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace NativeStudy;

internal static class RecursiveEmitter
{
    private const string Inline = "[System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]";

    public static void Append(StringBuilder source, MethodDeclarationSyntax method, string label, int months,
                              List<object> layout, bool instrument, string cache)
    {
        var parameters = method.ParameterList.Parameters;
        string name = method.Identifier.Text;
        string type = method.ReturnType.ToString();
        string args = string.Join(", ", parameters.Select(p => p.Identifier.Text));
        string signature = $"public {type} {name}{method.ParameterList}";
        string hit = instrument ? "CacheHits++;" : "";
        string miss = instrument ? "CacheMisses++;" : "";
        string memo = $"memo{name}";
        bool scalar = cache is "dense" or "column" or "mono" && parameters.Count == 0;
        int width = 1;
        string? denseIndex = null;
        string? denseBounds = null;
        if (cache is "dense" or "column" or "mono" && parameters.FirstOrDefault()?.Identifier.ValueText == "month" &&
            parameters.All(p => p.Type?.ToString() == "long") && (parameters.Count == 1 ||
            cache is "dense" or "column" && parameters.Count <= 3 && parameters.Skip(1).All(p => p.Identifier.ValueText is "timing" or "i" or "kind")))
        {
            denseIndex = "month";
            denseBounds = $"(ulong)month >= {months}UL";
            foreach (var parameter in parameters.Skip(1))
            {
                // Exact keys outside this layout use the same typed dictionary.
                // These capacities affect storage and speed, independent of domain validity.
                string keyPart = parameter.Identifier.ValueText;
                denseBounds += $" || (ulong){keyPart} >= 16UL";
                denseIndex = cache == "column"
                    ? $"(({denseIndex}) + {keyPart} * {checked(width * months)})"
                    : $"(({denseIndex}) * 16 + {keyPart})";
                width *= 16;
            }
        }
        bool dense = denseIndex is not null;
        layout.Add(new { label, type, storage = scalar ? "scalar" : dense ? "dense-with-exact-overflow" : cache == "legacy" ? "legacy-closure" : "typed-sparse", slots = dense ? months * width : 0 });
        if (scalar)
        {
            source.AppendLine($$"""
                private long stamp{{name}};
                private {{type}} value{{name}};
                {{Inline}}
                {{signature}}
                {
                    if (stamp{{name}} == Epoch) { {{hit}} return value{{name}}; }
                    return Fill{{name}}();
                }
                private {{type}} Fill{{name}}()
                {
                    if (stamp{{name}} == -Epoch) throw new InvalidOperationException("Cycle at {{label}}");
                    stamp{{name}} = -Epoch;
                    {{miss}}
                    try
                    {
                        value{{name}} = Compute{{name}}();
                        stamp{{name}} = Epoch;
                        return value{{name}};
                    }
                    catch { stamp{{name}} = 0; throw; }
                }
                """);
            return;
        }
        if (dense)
        {
            source.AppendLine($$"""
                private readonly long[] stamps{{name}} = new long[{{months * width}}];
                private readonly {{type}}[] values{{name}} = new {{type}}[{{months * width}}];
                {{Inline}}
                {{signature}}
                {
                    if ({{denseBounds}}) return Sparse{{name}}({{args}});
                    long index = {{denseIndex}};
                    if (stamps{{name}}[index] == Epoch) { {{hit}} return values{{name}}[index]; }
                    return Fill{{name}}(index, {{args}});
                }
                private {{type}} Fill{{name}}(long index, {{string.Join(", ", parameters)}})
                {
                    if (stamps{{name}}[index] == -Epoch) throw new InvalidOperationException("Cycle at {{label}}/" + month);
                    stamps{{name}}[index] = -Epoch;
                    {{miss}}
                    try
                    {
                        var value = Compute{{name}}({{args}});
                        values{{name}}[index] = value;
                        stamps{{name}}[index] = Epoch;
                        return value;
                    }
                    catch { stamps{{name}}[index] = 0; throw; }
                }
                """);
        }
        string keyTypes = string.Join(", ", parameters.Select(p => p.Type!.ToString()));
        var (keyType, key) = parameters.Count switch
        {
            0 => ("int", "0"),
            1 => (keyTypes, args),
            _ => ($"({keyTypes})", $"({args})"),
        };
        string sparseSignature = dense ? $"private {type} Sparse{name}{method.ParameterList}" : signature;
        if (cache == "legacy")
        {
            source.AppendLine($"private readonly Memo<{keyType},{type}> {memo} = new(1);");
            source.AppendLine($"{signature} => {memo}.Sparse(Epoch, {key}, () => Compute{name}({args}));");
            return;
        }
        source.AppendLine($$"""
            private readonly SparseMemo<{{keyType}}, {{type}}> {{memo}} = new();
            {{sparseSignature}}
            {
                if ({{memo}}.TryRead(Epoch, {{key}}, out var value)) { {{hit}} return value; }
                {{miss}}
                try
                {
                    value = Compute{{name}}({{args}});
                    {{memo}}.Set({{key}}, value);
                    return value;
                }
                catch { {{memo}}.Cancel({{key}}); throw; }
            }
            """);
    }
}
