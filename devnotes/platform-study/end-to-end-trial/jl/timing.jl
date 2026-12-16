function cyclic!(f,policies,T,q,n,N)
    w=length(policies)
    partials=zeros(T,q,w)
    Threads.@threads :static for worker in 1:w
        v=zeros(T,q,1)
        d=zeros(Int,T,0,1)
        ids=zeros(Int,1)
        for i in fld((worker-1)*N,w):fld(worker*N,w)-1
            fill!(v,0.)
            f(policies[worker],v,d,ids,1,mod(i,n))
            @views partials[:,:,worker] .+= v[:,:,1]
        end
    end
    return dropdims(sum(partials,dims=3),dims=3)
end

function timing(m,product,cols,dataset,refs)
    T,n=parse.(Int,readlines("$product/shape"))
    data,r=loadbook(m,product,dataset,refs)
    mode=ARGS[4]
    mode in ("cpu","recursive") || error("invalid mode $mode")
    dense=mode=="recursive" ? m.RECURSIVE_COUNTS : nothing
    policies=[NativeCells.LoopPolicy(data,r,0,m.LOOP_SIZES;recursive_counts=dense,months=T)
              for i in 1:Threads.nthreads()]
    N=parse(Int,ARGS[5])
    N>0 || error("empty timing book")
    f=m.report!
    args=(f,policies,T,first(cols),n,N)
    warm=@timed cyclic!(args...)
    pass=@timed cyclic!(args...)
    all(isfinite,pass.value) && warm.value==pass.value || error("unstable totals")
    write(ARGS[7],pass.value)
    println("{\"runs_s\":[",pass.time,"],\"warmup_s\":",warm.time,",\"flags\":0}")
end
