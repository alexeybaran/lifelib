include("../../native-performance-recovery/jl/changes.jl")
id = only(ARGS)
product = startswith(id,"S-") ? "ulsg" : "va"
source = read("../../native-study/julia/models/$product.jl",String)
function substitute(text, old, new)
    @assert length(findall(old,text)) == 1
    replace(text,old=>new)
end
if product == "ulsg"
    if startswith(id,"S-fee")
        expense = only(match(r"    @cell (function expenses\(.*?\n    end)"s,source).captures)
        println(substitute(replace(expense,"(t)::"=>"(t::Int)::"),"expense_claim * pols_death(t)",
                           "expense_claim * pols_death(t) + grace_fee(t)"))
        println("function grace_fee(t::Int)::Float64; return grace_mth(t) > 0 ? pols_if(t)/8.0 : 0.0; end")
    end
elseif startswith(id,"V-elif")
    base = revision(product,source,occursin("threshold",id) ? "regression-threshold" : "regression-guard")
    println(substitute(base,"t >= 2 || error(\"outside fee domain\")\n    if",
                            "if t < 2; error(\"outside fee domain\")\n    elseif"))
else
    current = startswith(id,"V-current")
    base = revision(product,source,current ? "current" : "base")
    addition = current ? "(is_wd_year(t) ? 1.0 : 0.0)" : "activity_fee(t)"
    println(substitute(base,"* pols_if(t)","* pols_if(t) + $addition"))
    if !current
        println("""
        function activity_fee(t::Int)::Float64
            if !is_anniv(t) || policy_year(t) == 1
                return is_wd_year(t) ? 1.0 : 0.0
            end
            return 0.0
        end""")
    end
end
