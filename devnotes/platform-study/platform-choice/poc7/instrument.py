"""Instrument a disposable native stage after applying any release patch."""
from pathlib import Path
import sys


def instrument(stage):
    cs = stage/'cs/Timing.cs'
    jl = stage/'jl/main.jl'
    source = cs.read_text()
    start = source.index('        var seconds=Enumerable.Range')
    end = source.index('        File.WriteAllBytes(output,packed);',start)
    source = source[:start]+'''        var packed=MemoryMarshal.AsBytes(sums[0].AsSpan()).ToArray();
        if (!sums[0].All(double.IsFinite)) throw new InvalidDataException("nonfinite warmup");
        var seconds=new double[3];
        var outputs=new string[3];
        for (int pass=0; pass<seconds.Length; ++pass)
        {
            seconds[pass]=Pass();
            var bytes=MemoryMarshal.AsBytes(sums[0].AsSpan());
            if (!bytes.SequenceEqual(packed)) throw new InvalidDataException($"unstable pass {pass}");
            outputs[pass]=Hash(bytes.ToArray());
        }
''' + source[end:]
    source = source.replace('new{runs_s=seconds','new{outputs,runs_s=seconds')
    if 'new{outputs,runs_s=seconds' not in source:
        raise ValueError('unknown C# timing report')
    julia = jl.read_text().replace('1:(mode == "recursive" ? 3 : 1)','1:3')
    if 'for _ in 1:3]' not in julia or 'first.value == pass.value' not in julia:
        raise ValueError('unknown Julia timing loop')
    cs.write_text(source)
    jl.write_text(julia)


if __name__ == '__main__':
    instrument(Path(sys.argv[1]))
