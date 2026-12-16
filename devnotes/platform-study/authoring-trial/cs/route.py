"""Roslyn authoring route. The editable sources are the pinned VA class and C# revisions below."""
import os
from pathlib import Path
import tempfile
import shutil
import sys
import subprocess

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[1] / "native-study/cs"


def replace(s, before, after):
    if s.count(before) != 1:
        raise ValueError(before)
    return s.replace(before, after)


def edit(case):
    src = (PORT / 'models/va.cs').read_text()
    # Remove the old running-prefix optimization, including its definition.
    src = src[:src.index('    // Whether a withdrawal has occurred so far')] + src[src.index('    // Whether any withdrawal falls'):]
    annual = """if (!IsActive(month)) return false;
        long first = TOfMonth(12 * (PolicyYear(month) - 1));
        if (first < TEntry() && WdThisYearInit()) return true;
        for (long u = Math.Max(TEntry(), first); u < Math.Min(first + 12, ProjLen()); u += 1)
        {
            if (IsWdTaken(u)) return true;
        }
        return false;"""
    if case == "withdrawal":
        annual = "return false;"
    if case == "current":
        annual = "return IsActive(month) && IsWdTaken(month);"
    src = replace(src, 'return IsActive(month) && WdInYear(Math.Min(AnnivMth(month), ProjLen() - 1));', annual)
    src = replace(src, '|| WdInYear(month)', '|| IsWdYear(month)')
    src = replace(src, 'return IsWdYear(month) ?', 'return IsWdYear(AnnivMth(month)) ?')
    if case == 'fee':
        src = replace(src, 'if (k <= 1)\n        {\n            return Assumptions.PhiGlwbCurr;',
                      'if (k <= 1)\n        {\n            return Assumptions.PhiGlwbCurr + 0.001;')
    if case in ('quarter', 'quarterdoc'):
        comment = '/// Opening VIX rate\n    ' if case == 'quarterdoc' else ''
        src = replace(src, '[Cell("phi_glwb_vix")]', comment + '[Cell("phi_glwb_vix")]')
        src = replace(src, 'double prior = default;\n        if (k <= 1)',
                      'if (k == 1 && SubaccountCount() == 3) return Assumptions.PhiGlwbCurr + 0.001;\n        double prior = default;\n        if (k <= 1)')
    if case == 'credit':
        anchor = 'total = total + SaPp(month, SubaccountId(j));\n        }\n        return total'
        src = replace(src, anchor, anchor + ' + (month == 0 && SubaccountCount() == 3 ? 1.0 : 0.0)')
    case = {'override':'month2', 'restore':'month1'}.get(case, case)
    helper = term = ''
    if case.startswith('lag'):
        lag = int(case[-1])
        term = f'(month >= {lag} ? 0.01 * Premiums(month - {lag}) : 0.0)'
    if case.startswith('month'):
        helper = f'private double FeeHelper(long month) {{ return month >= 2 ? 0.0{case[-1]} * Premiums(month - 2) : 0.0; }}'
        term = 'FeeHelper(month)'
    if case.startswith('amount'):
        helper = f'private double FeeHelper(double x) {{ return 0.0{case[-1]} * x; }}'
        term = '(month >= 2 ? FeeHelper(Premiums(month - 2)) : 0.0)'
    if case == 'guard':
        term = 'FeeHelper(month)'
        helper = '''private double FeeHelper(long month) { return month >= 2 ? PartialFee(month) : 0.0; }
    private double PartialFee(long month) {
        if (month < 2) throw new ArgumentException("eager history");
        return 0.01 * Premiums(month - 2);
    }'''
    if case == 'preissue':
        term = '(month >= 2 ? LateFee(month) : 0.0)'
        helper = '''private double LateFee(long month) {
        if (!IsActive(month)) throw new ArgumentException("outside contract");
        return 0.01 * Premiums(month - 2);
    }'''
    if term:
        anchor = 'return (acq + per_contract + per_av) * PolsIf(month)'
        src = replace(src, anchor, anchor + ' + ' + term)
    return replace(src, '[Cell("expenses")]', helper + '\n    [Cell("expenses")]')


def main(out, *cases):
    out = Path(out).resolve()
    out.mkdir(exist_ok=True, parents=True)
    if cases == ('--contracts',):
        for name in ('amount1','guard','month1','override','restore'):
            (out / (name + '.cs')).write_text(edit(name))
    for case in cases:
        if case == '--contracts':
            continue
        if case in ('h1', 'h2') or case.startswith('edit'):
            source = out / (case + '.cs')
            if not source.exists():
                shutil.copy(out / 'edit.cs', source)
        else:
            (out / (case + '.cs')).write_text(edit(case))
    with tempfile.TemporaryDirectory(prefix='cs', dir='/tmp') as tmp:
        tmp = Path(tmp)
        for path in [HERE/'Route.csproj', HERE/'Program.cs']:
            shutil.copy(path, tmp)
        (tmp/'NativeStudy').mkdir()
        for path in [*PORT.glob('*.cs'), PORT/'NativeStudy.csproj']:
            shutil.copy(path, tmp/'NativeStudy')
        subprocess.run(['dotnet','build','-c','Release','--disable-build-servers'],cwd=tmp,check=True)
        subprocess.run(['dotnet',tmp/'bin/Release/net10.0/Route.dll',out,*cases],cwd=HERE,check=True)


if __name__ == '__main__':
    main(*sys.argv[1:])
