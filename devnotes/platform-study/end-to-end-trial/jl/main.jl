using SHA
include("NativeCells.jl")
using .NativeCells
include("changes.jl")
include("bind.jl")
include("timing.jl")
const OUT=first(ARGS)
const TIMING=length(ARGS)>=2 && ARGS[2]=="timing"
const selected=length(ARGS)>=3 ? ARGS[3] : ""
println("Julia ",VERSION," threads=",Threads.nthreads()," PATH=",ENV["PATH"]," command=",Base.julia_cmd())

tsv(file) = [split(line,'\t') for line in readlines(file)]
function loadbook(m, product, dataset, overrides)
    refs = Dict(k => (ty=="int" ? parse(Int,v) : parse(Float64,v))
                for (k,ty,v) in tsv("$product/refs"))
    merge!(refs,overrides)
    r = m.Refs((refs[String(k)] for k in fieldnames(m.Refs))...)
    schema = Dict(key=>spec for (key,spec...) in tsv("$product/schema"))
    extra = Dict(key=>parse.(Float64,nums) for (key,nums...) in tsv("$product/inline"))
    arrays = map(fieldnames(m.Data)) do k
        key = String(k)
        haskey(extra,key) && return extra[key]
        kind,ty,value,shape... = schema[key]
        kind=="scalar" && return parse(Int,value)
        T = Dict("float64"=>Float64,"int64"=>Int64)[ty]
        reshape(copy(reinterpret(T,read("$dataset/$key.bin"))),parse.(Int,shape)...)
    end
    return m.Data(arrays...),r
end

const compiled=Dict{Module,String}()
function generate(m,product,case)
    outputs=tsv("$product/outputs")
    product=="va" && (!TIMING || selected=="amount2-2") && append!(outputs,[["lapse_wd_factor"],["bonus_pp"]])
    disc=TIMING ? [] : tsv("$product/discrete")
    writes=Expr[]
    for (target,cols) in ((:values,outputs),(:discrete,disc))
        for (j,col) in enumerate(cols)
            key,extra... = col
            args=map(extra) do a
                isnothing(tryparse(Int,a)) ? :(p.assumptions.$(Symbol(a))) : parse(Int,a)
            end
            push!(writes,:($target[t+1,$j,i] = $(Symbol(key))(p,t,$(args...))))
        end
    end
    # Generate a static union of reachable lagged producers, including dormant branches.
    history=plan(m,product,case,vcat(outputs,disc))
    code=quote
        function report!(p,values,discrete,ids,i,row)
            NativeCells.reset!(p,row)
            ids[i]=point_id(p)
            h=proj_len(p)
            0 <= h <= size(values,1) || error("invalid projection length")
            for t in 0:h-1
                if p.recursive===nothing
                    let policy=p, month=t
                        $(history...)
                    end
                end
                $(writes...)
            end
        end
    end
    key=string(Base.remove_linenums!(deepcopy(code)))
    if get(compiled,m,"")!=key
        Core.eval(m,code)
        compiled[m]=key
    end
    write(joinpath(OUT,"$product-$case.loop.jl"),string(Base.remove_linenums!(code)))
    return (length(outputs),length(disc))
end

function run!(f,p,shape)
    T,n,q,d=shape
    values=zeros(T,q,n)
    discrete=zeros(Int,T,d,n)
    ids=zeros(Int,n)
    for i in 1:n
        f(p,values,discrete,ids,i,i-1)
    end
    all(isfinite,values) || error("nonfinite")
    allunique(ids) || error("duplicate IDs")
    return (;values,discrete,ids,flags=zeros(Int,n))
end

function execute(m,product,cols,case,dataset,label,refs)
    T,n=parse.(Int,readlines("$product/shape"))
    data,r=loadbook(m,product,dataset,refs)
    if hasproperty(data,:fund_sub_count)
        maximum(data.fund_sub_count)<=size(data.fund_sub_ids,2) || error("unsupported subaccount width")
    end
    for mode in ("recursive","cpu")
        dense=mode=="recursive" ? m.RECURSIVE_COUNTS : nothing
        p=NativeCells.LoopPolicy(data,r,0,m.LOOP_SIZES; recursive_counts=dense,months=T)
        f=m.report!
        calc=@timed Base.invokelatest(run!,f,p,(T,n,cols...))
        dest=mkpath(joinpath(OUT,mode,label))
        for (key,v) in pairs(calc.value)
            write(joinpath(dest,"$key.bin"),v)
        end
        println(join((label,mode,Base.get_world_counter(),calc.time,calc.compile_time,calc.bytes,
            Base.summarysize(p),bytes2hex(sha256(read(joinpath(dest,"values.bin"))))),"\t"))
        flush(stdout)
    end
end

function main(product)
    target=selected=="amount2-original" ? "amount2-2" : selected
    wanted=filter(x->target=="breadth" ? product!="va" : target=="va" ? product=="va" : isempty(target) || x[3]==target,jobs(product))
    isempty(wanted) && return
    file="models/$product.jl"
    text=read(file,String)
    m=Base.include_string(Main,text,file)
    
    for (case,dataset,label,refs) in wanted
        Base.invokelatest(edit!,m,product,text,case)
        cols=Base.invokelatest(generate,m,product,case)
        TIMING && return Base.invokelatest(timing,m,product,cols,dataset,refs)
        Base.invokelatest(execute,m,product,cols,case,dataset,label,refs)
    end
end
for product in ("va","myga","ulsg")
    main(product)
end
