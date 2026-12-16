const prior=Dict{Tuple{Module,Symbol},String}()

function edit!(m,product,text,case)
    source=revision(product,text,case)
    empty!(active)
    path=joinpath(OUT,"$product-$case.jl")
    write(path,source)
    cells=Set(Symbol.(keys(m.CELL_IDS)))
    refs=Set(fieldnames(m.Refs))
    methods=Dict{Symbol,Any}()
    for f in Meta.parseall(source;filename=basename(path)).args
        f isa LineNumberNode && continue
        f.head==:macrocall && f.args[1]==GlobalRef(Core,Symbol("@doc")) && (f=f.args[end])
        f.head==:function || error("expected typed function in $path")
        sig,result=f.args[1].args
        name,param=sig.args
        haskey(methods,name) && error("$path duplicate $name")
        methods[name]=(param,result,f.args[2])
    end
    supported=union(cells,keys(methods))
    open(path*".edges","w") do edges
        for (name,(param,result,body)) in methods
            key,ty=param.args
            cell=NativeCells.Definition(name,[key],result,body)
            active[name]=cell
            for e in NativeCells.dependencies(cell,supported)
                println(edges,join(e,"\t"))
            end
            locals=NativeCells.local_names!(Set([key]),body)
            code=NativeCells.bind(body,supported,refs,locals)
            target=name
            if name in cells
                _,args,decl=m.LOOP_SIGNATURES[m.CELL_IDS[String(name)]]
                ty==:Int && length(args)==1 && decl==result || error("$path incompatible signature $name at $(body.args[1])")
                target=Symbol(:live_,name)
                if !haskey(prior,(m,name))
                    wrapper=Symbol(:body_,name)
                    Core.eval(m,:(@noinline function $wrapper(policy::NativeCells.LoopPolicy,$param)::$result
                        Base.invoke_in_world(Base.tls_world_age(),$target,policy,$key)::$result
                    end))
                end
            end
            def=:(function $target(policy::NativeCells.LoopPolicy,$param)::$result
                $code
            end)
            fingerprint=string(Base.remove_linenums!(deepcopy(def)))
            if get(prior,(m,name),"")!=fingerprint
                # A signature edit means replacement, not an added overload.
                if !(name in cells) && haskey(prior,(m,name))
                    old=Base.invokelatest(getfield,m,name)
                    Base.delete_method(only(Base.invokelatest(methods_of_helper,old)))
                end
                Core.eval(m,def)
                prior[(m,name)]=fingerprint
            end
        end
    end
end

function plan(m,product,case,roots)
    tree=Meta.parse(read("models/$product.jl",String))
    macrocall=only(x for x in tree.args[end].args if x isa Expr && x.head==:macrocall && x.args[1]==Symbol("@cells"))
    cells=Dict(c.name=>c for c in NativeCells.definitions(macrocall.args[end]))
    for (name,cell) in active
        cells[name]=cell
    end
    names=Set(keys(cells))
    visited=Set{Symbol}()
    reachable=NativeCells.Definition[]
    function visit(n)
        n in visited && return
        push!(visited,n)
        c=cells[n]
        for (_,callee,_) in NativeCells.dependencies(c,names)
            visit(callee)
        end
        push!(reachable,c)
    end
    foreach(x->visit(Symbol(first(x))),roots)
    visit(:proj_len)
    visit(:point_id)
    refs=Set(fieldnames(m.Refs))
    statements=NativeCells.history_statements(reachable,names,refs)
    path=joinpath(OUT,"$product-$case.graph")
    open(path,"w") do io
        for c in reachable, e in NativeCells.dependencies(c,names)
            println(io,join(e,"\t"))
        end
        println(io,"warm ",join(string.(statements),"; "))
    end
    return statements
end
const active=Dict{Symbol,NativeCells.Definition}()
methods_of_helper(f)=collect(methods(f))
