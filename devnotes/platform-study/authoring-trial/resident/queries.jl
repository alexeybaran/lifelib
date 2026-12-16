include(joinpath(@__DIR__,"..","jl","capture.jl"))
const data0 = VA.Data((getproperty(fields,k) for k in fieldnames(VA.Data))...)
const gold = Dict(name=>reinterpret(Float64,read(joinpath(ARGS[3],name)))
                  for name in ("month1","month2","override"))
function checked(name,rate)
    r = VA.Refs((k == :phi_glwb_curr ? rate : getproperty(values,k) for k in fieldnames(VA.Refs))...)
    p = NativeCells.Policy(data0,r,5;months=735,cells=length(VA.CELL_IDS))
    NativeCells.reset!(p,5)
    for t in 0:719
        x,y = VA.net_cf(p,t),gold[name][t+1]
        @assert isfinite(x) && (y!=0 || x==0) && abs(x-y)<=1e-6+1e-10*abs(y)
    end
    p
end
function warm(p)
    for j in 1:1000
        @assert abs(VA.net_cf(p,2)-gold["month1"][3])<=1e-6
    end
end
for i in 0:5
    start=time_ns()
    capture(joinpath(ARGS[4],"month1.jl"))
    p=Base.invokelatest(checked,"month1",0.0125)
    a=time_ns()
    Base.invokelatest(warm,p)
    b=time_ns()
    capture(joinpath(ARGS[4],"month2.jl"))
    Base.invokelatest(checked,"month2",0.0125)
    c=time_ns()
    Base.invokelatest(checked,"override",0.0135)
    d=time_ns()
    println(json(Dict("route"=>"jl","i"=>i,"load"=>(a-start)*1e-9,"query"=>(b-a)*1e-12,
                      "edit"=>(c-b)*1e-9,"assumption"=>(d-c)*1e-9)))
end
