include(joinpath(pwd(),"main.jl"))

function analyze(body)
    source = """
    module TestClock
    using ..NativeCells
    struct Refs end
    struct Data end
    @cells begin
        @cell function proj_len()::Int
            return 12
        end
        @cell function point_id()::Int
            return idx
        end
        @cell function stock(t)::Float64
            return t == 0 ? 1.0 : stock(t-1)+1.0
        end
        @cell function ahead(t)::Float64
            return t < 10 ? stock(t+2) : 0.0
        end
        @cell function output(t)::Float64
            $body
        end
    end
    end
    """
    m = build_model(source,"","testclock.jl";recursive=false)
    Base.invokelatest() do
        try
            code,_ = scheduled_report(m,[["output"]],[],m.Data(),m.Refs(),12)
            Core.eval(m,code)
            return Base.invokelatest() do
                join(("$(node.name):$delay:$depth" for (node,delay,_,depth,_,_) in m.SCHEDULE_PLAN)," ")
            end
        catch err
            msg = sprint(showerror,err)
            occursin("same-tick Cell cycle",msg) && return "same-tick"
            occursin("infeasible future dependency cycle",msg) && return "positive-cycle"
            rethrow()
        end
    end
end

for line in readlines(joinpath(@__DIR__,"cases.tsv"))[2:end]
    label,expected,_,body,_ = split(line,'\t')
    actual = analyze(body)
    actual in split(expected,'|') || error("$label expected $expected, got $actual")
    println(label," ",actual)
end
