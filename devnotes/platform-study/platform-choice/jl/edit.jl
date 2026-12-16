include("../../native-performance-recovery/jl/changes.jl")
id = only(ARGS)
product = (startswith(id,"M-") || id == "U1") ? "myga" : "va"
source = read("../../native-study/julia/models/$product.jl",String)
function cell(name)
    body = only(match(Regex("    @cell (function $name\\(.*?\\n    end)", "s"), source).captures)
    replace(body,"(t)::"=>"(t::Int)::")
end
function edit(text, old, extra)
    @assert length(findall(old,text)) == 1
    replace(text,old=>extra)
end
if product == "myga"
    c, e = cell("commissions"), cell("expenses")
    if id in ("M-forward","M-cycle")
        c = edit(c,"* premiums(t)","* premiums(t) + 0.01 * expenses(t)")
    end
    if id in ("M-reverse","M-cycle")
        e = edit(e,"* pols_if(t)","* pols_if(t) + 0.01 * commissions(t)")
    end
    if id == "U1"
        e = edit(e,"* pols_if(t)","* pols_if(t) + (t >= 4 ? 0.015625 * commissions(t - 3) : 0.0)")
    end
    println(c,"\n",e)
else
    base = revision(product,source,"amount2")
    if id == "U2"
        println(edit(base,"0.02*x","0.01375*x + (x > 0 ? 0.625 : 0.0)"))
    elseif id == "V-upstream"
        println(base,"\n",edit(cell("premiums"),"* pols_if(t)","* pols_if(t) * 1.01"))
    else
        println(edit(base,"t >= 2 ?",id == "V-start" ? "t >= 3 ?" : "t >= 1 ?"))
    end
end
