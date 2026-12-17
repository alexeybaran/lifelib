include("main.jl")

function open_policy(m, rate)
    data, refs = loadbook(m, Dict("phi_glwb_curr"=>rate))
    months, count = parse.(Int, readlines("shape"))
    counters = NativeCells.Counters(0,0)
    policy(row) = NativeCells.Policy(data, refs, row, m.SCALAR_COUNTS, m.INDEXED_COUNTS, months; counters)
    ids = vec(data.point_id)
    row = only(findall(==(6), ids)) - 1
    return (;m, ids, row, months, policy, p=policy(row), counters)
end

function output(s, op, digest)
    m, p = s.m, s.p
    value = m.net_cf(p, 2)
    extra = ""
    if op == "series"
        extra = ",\"series\":" * string([m.net_cf(p,t) for t=0:s.months-1])
    elseif op == "portfolio" || op == "pause_portfolio"
        rows = String[]
        for (i,id) in enumerate(s.ids)
            if op == "pause_portfolio" && i == 2
                println("{\"revision\":\"$digest\",\"completed\":1,\"pending\":true}")
                flush(stdout)
                if readline(stdin) != "continue"
                    println("{\"revision\":\"$digest\",\"error\":\"cancelled\"}")
                    return
                end
            end
            q = s.policy(i-1)
            push!(rows, "[$id," * string([m.net_cf(q,t) for t=0:s.months-1]) * "]")
        end
        extra = ",\"rows\":[" * join(rows,",") * "]"
    elseif op == "trace"
        x = m.premiums(p,0)
        extra = ",\"premium\":$x,\"expense\":$(m.expenses(p,2)),\"fee\":$(m.fee_by_amount(p,x))"
    end
    println("{\"id\":6,\"revision\":\"$digest\",\"net\":$value,\"error\":null,\"hits\":$(s.counters.hits),\"misses\":$(s.counters.misses)$extra}")
end

function serve()
    file = "models/va.jl"
    source = read(file,String)
    base = revision("va",source,"amount2")
    state = nothing
    edits, assumption, lag, fee = "", 0.0125, 2, 0.02
    for line in eachline(stdin)
        op, arg = split(line,'\t')
        try
            a = op=="assumption" ? parse(Float64,arg) : assumption
            l = op=="lag" ? parse(Int,arg) : lag
            r = op=="rate" ? parse(Float64,arg) : fee
            isfinite(a) && isfinite(r) && 1<=l<=735 || error("invalid edit")
            change = replace(base,"0.02*x"=>"$r*x","t >= 2 ?"=>"t >= $l ?","premiums(t - 2)"=>"premiums(t - $l)")
            m = change == edits ? state.m : build_model(source,change,file)
            trial = change == edits && a == assumption ? state : Base.invokelatest(open_policy,m,a)
            digest = bytes2hex(sha256(source * change * string(a)))
            Base.invokelatest(output,trial,op,digest)
            state, edits, assumption, lag, fee = trial, change, a, l, r
        catch err
            showerror(stderr,err,catch_backtrace())
            println("{\"error\":\"invalid edit or projection\"}")
        end
        flush(stdout)
    end
end
serve()
