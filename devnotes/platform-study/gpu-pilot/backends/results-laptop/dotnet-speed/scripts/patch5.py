"""Speed copy, change 5 (AOT build only, #if AOT): the result line's JSON through a source-generated serializer
context, since NativeAOT cannot create System.Text.Json's reflection converters at run time. Model code unchanged."""
import os
C = os.path.expanduser("~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet-speed")
p = f"{C}/src/Data.cs"
d = open(p).read()
assert "AOT" not in d
old = "        Console.WriteLine(JsonSerializer.Serialize(o));\n"
assert d.count(old) == 1
d = d.replace(old, """#if AOT
        Console.WriteLine(JsonSerializer.Serialize(o, AotJson.Default.DictionaryStringObject));
#else
        Console.WriteLine(JsonSerializer.Serialize(o));
#endif
""")
d += """
#if AOT
// the result line's value types, for the AOT build's source-generated serializer
[System.Text.Json.Serialization.JsonSerializable(typeof(Dictionary<string, object>))]
[System.Text.Json.Serialization.JsonSerializable(typeof(List<double>))]
[System.Text.Json.Serialization.JsonSerializable(typeof(List<long>))]
[System.Text.Json.Serialization.JsonSerializable(typeof(List<string>))]
[System.Text.Json.Serialization.JsonSerializable(typeof(List<object>))]
[System.Text.Json.Serialization.JsonSerializable(typeof(List<Dictionary<string, object>>))]
[System.Text.Json.Serialization.JsonSerializable(typeof(Dictionary<string, double>))]
[System.Text.Json.Serialization.JsonSerializable(typeof(Dictionary<string, long>))]
[System.Text.Json.Serialization.JsonSerializable(typeof(double[]))]
[System.Text.Json.Serialization.JsonSerializable(typeof(long[]))]
[System.Text.Json.Serialization.JsonSerializable(typeof(int[]))]
[System.Text.Json.Serialization.JsonSerializable(typeof(string[]))]
[System.Text.Json.Serialization.JsonSerializable(typeof(object[]))]
[System.Text.Json.Serialization.JsonSerializable(typeof(string))]
[System.Text.Json.Serialization.JsonSerializable(typeof(bool))]
[System.Text.Json.Serialization.JsonSerializable(typeof(int))]
[System.Text.Json.Serialization.JsonSerializable(typeof(long))]
[System.Text.Json.Serialization.JsonSerializable(typeof(double))]
[System.Text.Json.Serialization.JsonSerializable(typeof(float))]
internal partial class AotJson : System.Text.Json.Serialization.JsonSerializerContext { }
#endif
"""
open(p, "w").write(d)
print("patched 5")
