"""Generate an exhaustive caller from the common (policy, month) domain.
No claim of native dependency discovery for these scalar probes."""
import json,subprocess,tempfile,time,sys,shutil
from pathlib import Path
src={
'cpp':"""#include <cstdio>
double helper(int p,int u,double rate){return rate*(p*100+u);}
double fee(int p,int t,double rate){return t>=2 ? helper(p,t-2,rate):0.;}
int main(){for(int p=1;p<=23;p++)for(int t=0;t<6;t++)printf("%d %d %.17g\\n",p,t,fee(p,t,0.01));}""",
'rs':"""fn helper(p:i64,u:i64,rate:f64)->f64{rate*((p*100+u) as f64)}
fn fee(p:i64,t:i64,rate:f64)->f64{if t>=2 {helper(p,t-2,rate)} else {0.0}}
fn main(){for p in 1..24 {for t in 0..6 {println!("{} {} {}",p,t,fee(p,t,0.01));}}}""",
'jl':"""helper(p::Int,u::Int,rate::Float64)=rate*(p*100+u)
fee(p::Int,t::Int,rate::Float64)=t>=2 ? helper(p,t-2,rate) : 0.0
for p in 1:23,t in 0:5
 println(p," ",t," ",fee(p,t,0.01))
end""",
'cs':"""static double helper(int p,int u,double rate)=>rate*(p*100+u);
static double fee(int p,int t,double rate)=>t>=2 ? helper(p,t-2,rate):0.0;
for(int p=1;p<=23;p++)for(int t=0;t<6;t++)System.Console.WriteLine($"{p} {t} {fee(p,t,0.01):R}");""",
'py':"""def helper(p:int,u:int,rate:float)->float:
    return rate*(p*100+u)
def fee(p:int,t:int,rate:float)->float:
    return helper(p,t-2,rate) if t>=2 else 0.0
for p in range(1,24):
    for t in range(6):
        print(p,t,fee(p,t,0.01))""",
'mojo':"""def helper(p:Int,u:Int,rate:Float64)->Float64:
    return rate*Float64(p*100+u)
def fee(p:Int,t:Int,rate:Float64)->Float64:
    if t>=2:
        return helper(p,t-2,rate)
    return 0.0
def main():
    for p in range(1,24):
        for t in range(6):
            print(p,t,fee(p,t,0.01))"""}
src['codon']=src['py']
commands={'cpp':'g++ -ffp-contract=off main.cpp -o run','rs':'rustc main.rs -o run','jl':'julia --startup-file=no main.jl','cs':'dotnet run -c Release','py':'python main.py','mojo':'mojo main.mojo','codon':'codon run main.codon'}
def check(lang):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        if lang=='cs':
            (path/'test.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>')
        for factor in [1,2,3]:
            start=time.monotonic()
            body=src[lang].replace('rate*',f'{factor}*rate*' if lang not in ('mojo','rs') else f'{factor}.0*rate*')
            (path/('main.'+lang)).write_text(body)
            def run(cmd):
                return subprocess.check_output(cmd.split(),cwd=path,text=True,timeout=120)
            out=run(commands[lang])
            if lang in ('cpp','rs'): out=run('./run')
            rows=[list(map(float,x.split())) for x in out.splitlines()]
            assert len(rows)==138
            for i,(p,t,v) in enumerate(rows):
                assert (p,t)==(1+i//6,i%6)
                expected=0 if t<2 else factor*(p+(t-2)/100)
                assert abs(v-expected)<1e-10,(p,t,v,expected)
            print(json.dumps(dict(route=lang,factor=factor,checked=len(rows),policy6=rows[30:36],wall=time.monotonic()-start)),flush=True)
if __name__=='__main__': check(sys.argv[1])
