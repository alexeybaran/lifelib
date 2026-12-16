include(joinpath(ARGS[1],"NativeCells.jl"))
include(joinpath(ARGS[1],"models","va.jl"))
include(joinpath(ARGS[3],"inputs.jl"))
include(joinpath(ARGS[3],"report.jl"))
using SHA
# Avoid routing identity through the inherited FP64 memo table.
Core.eval(VA, :(point_id(p::NativeCells.Policy) = body_point_id(p)))


json(x::Union{Number,Bool}) = string(x)
json(x::String) = "\"" * replace(x,"\\"=>"\\\\","\""=>"\\\"","\n"=>"\\n","\t"=>"\\t") * "\""
json(x::Symbol) = json(string(x))
json(x::AbstractVector) = "[" * join(json.(x),",") * "]"
json(x::AbstractDict) = "{" * join((json(k)*":"*json(v) for (k,v) in x),",") * "}"
json(x::Expr) = json(Any[x.head; [a for a in x.args if !(a isa LineNumberNode)]])

const prior = Dict{Symbol,String}()
const names = Set(Symbol.(keys(VA.CELL_IDS)))
const refs = Set(fieldnames(VA.Refs))

function capture(path)
    tree = Meta.parseall(read(path,String);filename=basename(path))
    methods = Dict{Symbol,Any}()
    for f in tree.args
        f isa LineNumberNode && continue
        doc = f.head == :macrocall && f.args[1] == GlobalRef(Core,Symbol("@doc"))
        doc && (f = f.args[end])
        @assert f.head == :function
        sig,rt = f.args[1].args
        n,param = sig.args
        arg,ty = param.args
        haskey(methods,n) && error("overload $n")
        methods[n] = Dict{String,Any}("parameter"=>[arg,ty],"doc"=>doc,"result"=>rt,
                                      "body"=>f.args[2],"line"=>f.args[2].args[1].line)
    end
    supported = union(names,keys(methods))
    for (n,m) in methods
        arg,ty = m["parameter"]
        body = m["body"]
        calls = Any[]
        function visit(x,line,guards)
            if x isa LineNumberNode
                return x.line
            elseif x isa Expr
                if x.head == :call && x.args[1] in supported
                    target = x.args[1]
                    push!(calls,Dict("target"=>target,"line"=>line,"keys"=>string.(x.args[2:end]),"guards"=>guards))
                end
                for (i,a) in enumerate(x.args)
                    g = x.head in (:if,:elseif,:&&,:||) && i > 1 ?
                        [guards; (i == 3 || x.head == :|| ? "!" : "")*string(x.args[1])] : guards
                    line = visit(a,line,g)
                end
            end
            line
        end
        visit(body,m["line"],String[])
        m["calls"] = calls
        locals = NativeCells.local_names!(Set([arg]),body)
        code = NativeCells.bind(body,supported,refs,locals)
        name = n in names ? Symbol(:live_,n) : n
        rt = m["result"]
        def = :(function $name(policy::NativeCells.Policy,$arg::$ty)::$rt
                    $code
                end)
        key = string(Base.remove_linenums!(deepcopy(def)))
        m["redefined"] = get(prior,n,"") != key
        if n in names && !haskey(prior,n)
            # Keep recursive callers compiled across revisions. Dynamic dispatch
            # is limited to the seven editable bodies, behind their typed caches.
            wrapper = Symbol(:body_,n)
            Core.eval(VA, :(function $wrapper(policy::NativeCells.Policy,$arg::$ty)::$rt
                Base.invoke_in_world(Base.tls_world_age(),$name,policy,$arg)::$rt
            end))
        end
        if m["redefined"]
            Core.eval(VA,def)
            prior[n] = key
        end
    end
    methods
end

typed(x::Int64,flag::Bool,y::Float64) = (x,flag,y)
function checktypes()
    x = Int64(2)^53 + 1
    y = 19324.641075617797
    @assert typed(x,true,y) === (x,true,y) && typed(x,false,y) === (x,false,y)
    try
        typed(y,true,y)
        error("unexpected narrowing")
    catch e
        e isa MethodError || rethrow()
    end
    Dict("id"=>x,"flags"=>[true,false],"amount"=>y,"narrowing"=>"MethodError")
end
const snapshots = Dict{String,Any}()
function isolate()
    @sync for key in ("month1","override")
        @async begin
            world,p,refs0,out = snapshots[key]
            for i in 1:3
                yield()
                NativeCells.reset!(p,5)
                @assert Base.invoke_in_world(world,VA.net_cf,p,2) == out[3,14,6]
            end
        end
    end
    @assert snapshots["month1"][4] == snapshots["restore"][4]
    @assert snapshots["month1"][4] != snapshots["override"][4]
    return "two pinned worlds, three interleaved reads each and full restore"
end
function faults(case,p)
    tested = Dict{String,String}()
    if case in ("guard","preissue")
        NativeCells.reset!(p,case == "guard" ? 0 : 22)
        key = case == "guard" ? :partial_fee : :late_fee
        f = Base.invokelatest(getfield,VA,key)
        for t in (case == "guard" ? 1 : 2,19324.641075617797)
            try
                Base.invokelatest(f,p,t)
                error("unsafe call accepted")
            catch e
                if t isa Int
                    @assert e isa ErrorException && e.msg in ("outside contract","eager history")
                    frame = first(filter(x -> x.func == key,stacktrace(catch_backtrace())))
                    tested["guard"] = string(frame," ",e.msg," policy ",p.row+1," month ",t)
                else
                    @assert e isa MethodError
                    tested["argument"] = string(key," ",typeof(t)," rejected ",typeof(e))
                end
            end
        end
    end
    tested
end
function trial(case)
    path = joinpath(ARGS[4],case)
    start = Base.get_world_counter()
    timing = @timed capture(path*".jl")
    @info "bound" case
    refs0 = VA.Refs((case == "override" && k == :phi_glwb_curr ? 0.0135 : getproperty(values,k) for k in fieldnames(VA.Refs))...)
    data = VA.Data((getproperty(fields,k) for k in fieldnames(VA.Data))...)
    p = NativeCells.Policy(data,refs0,0;months=735,cells=length(VA.CELL_IDS))
    first = data.point_id[1]
    data.point_id[1] = 2^53 + 1
    @assert VA.point_id(p) === 2^53 + 1
    data.point_id[1] = first
    calc = @timed Base.invokelatest(report,p,refs0,case in ("withdrawal","current"))
    out,ids,disc = calc.value
    write(path*".i64",disc)
    write(path*".ids",ids)
    @assert all(isfinite,out) && ids == vec(data.point_id)[1:23]
    write(path*".bin",out)
    for (n,m) in timing.value
        name = n in names ? Symbol(:live_,n) : n
        fun = Base.invokelatest(getfield,VA,name)
        ty = getfield(Base,m["parameter"][2])
        m["dispatch"] = string(Base.invokelatest(which,fun,(typeof(p),ty)))
        m["inference"] = string(Base.invokelatest(Base.return_types,fun,(typeof(p),ty)))
        for edge in m["calls"]
            fn = Base.invokelatest(getfield,VA,edge["target"])
            argtype = haskey(timing.value,edge["target"]) ? getfield(Base,timing.value[edge["target"]]["parameter"][2]) : Int
            edge["resolved"] = string(Base.invokelatest(which,fn,(typeof(p),fill(argtype,length(edge["keys"]))...)))
        end
    end
    metadata = Dict("ids"=>ids,"typed"=>checktypes(),"world"=>[start,Base.get_world_counter()],
        "bind_s"=>timing.time,"projection_s"=>calc.time,"compile_s"=>calc.compile_time,
        "output"=>bytes2hex(sha256(read(path*".bin"))),"source"=>bytes2hex(sha256(read(path*".jl"))),
        "id6_month2"=>out[3,14,6])
    metadata["faults"] = faults(case,p)
    if case in ("month1","override","restore")
        snapshots[case] = (Base.get_world_counter(),p,refs0,out)
        length(snapshots) == 3 && (metadata["sessions"] = isolate())
    end
    overrides = case == "override" ? Dict("phi_glwb_curr"=>refs0.phi_glwb_curr) : Dict()
    write(path*".capture",json(Dict("binding"=>timing.value,"native"=>metadata,"refs"=>overrides)))
    println(case, " ",json(metadata))
end
foreach(trial,ARGS[5:end])
