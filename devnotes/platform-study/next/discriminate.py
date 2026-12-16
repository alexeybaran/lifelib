from pathlib import Path
import sys
if sys.argv[1]=='roslyn':
    path=Path('Program.cs')
    text=path.read_text().replace('0.01 * Premiums(month - {lag})','FeeHelper(Premiums(month - {lag}))')
    text=text.replace('raw.Replace(original, original[..^1]', 'raw.Insert(raw.IndexOf("public double Expenses(long month)",StringComparison.Ordinal) + raw[raw.IndexOf("public double Expenses(long month)",StringComparison.Ordinal)..].IndexOf("{",StringComparison.Ordinal)+1," static double FeeHelper(double x) => 0.01*x; ").Replace(original, original[..^1]')
    path.write_text(text)
else:
    path=Path('fee.txt')
    path.write_text('(t >= LAG ? fee_helper(premiums(t - LAG)) : 0.0)')
    path=Path('semantic.jl')
    path.write_text(path.read_text().replace('needle =','source *= "\\nfee_helper(x::Float64) = 0.01*x\\n"\nneedle =',1))
