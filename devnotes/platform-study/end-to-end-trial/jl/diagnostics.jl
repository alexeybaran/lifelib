# A bounded binder/cache probe, separate from full VA.
include("NativeCells.jl")
include("bind.jl")
const OUT=mktempdir()
revision(product,text,case)=text
module Probe
using ..NativeCells
struct Refs end
const evaluations=Ref(0)
@cells begin
    @cell function point_id()::Int
        return data.ids[idx+1]
    end
    @cell function expenses(t)::Float64
        return 0.0
    end
end
end

const premium=19324.641075617797
const ids=Int64[2^53,2^53+1]
policy=NativeCells.LoopPolicy((;ids,premium),Probe.Refs(),0,Probe.LOOP_SIZES)
function revision_text(sig,expr,rt="Float64")
    """
    function expenses(t::Int)::$rt
        evaluations[]+=1
        return renamed_charge(data.premium)
    end
    function renamed_charge(x::$sig)::Float64
        return $expr
    end
    """
end
function test!(p,text,label)
    edit!(Probe,"probe",text,label)
    Base.invokelatest(observe!,p,label)
end
function observe!(p,label)
    helper=Probe.renamed_charge
    signature=(typeof(p),Float64)
    results=Dict{Tuple{Int64,Bool,Float64},Float64}()
    for row in 0:1, flag in (false,true)
        NativeCells.reset!(p,row)
        id=Probe.point_id(p)
        @assert id===ids[row+1]
        before=Probe.evaluations[]
        cash=Probe.expenses(p,Int(flag))
        @assert Probe.expenses(p,Int(flag))===cash && Probe.evaluations[]==before+1
        results[(id,flag,premium)]=cash
    end
    @assert length(results)==4
    println(label," world=",Base.get_world_counter()," method=",which(helper,signature),
            " inferred=",Base.return_types(helper,signature)," results=",results)
    results
end
original=revision_text("Float64","0.02*x")
a=test!(policy,original,"original")
b=test!(policy,revision_text("Real","isodd(point_id()) ? 0 : 0.02*x"),"mixed")
@assert all(==(0.02*premium),values(a)) && count(==(0.),values(b))==2
for (label,text,err) in [("narrow",revision_text("Int","0.02*x"),MethodError),
                         ("bad-return",revision_text("Float64","0.02*x","Int"),ErrorException)]
    try
        test!(policy,text,label)
        error("unexpected success")
    catch e
        @assert e isa err
        if e isa ErrorException
            @assert occursin("incompatible signature",e.msg)
        end
        println(label," rejected ",sprint(showerror,e))
    end
    @assert test!(policy,original,"rollback")==a
end
