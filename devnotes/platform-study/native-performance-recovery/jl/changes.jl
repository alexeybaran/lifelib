# Model fixtures. Each text revision is applied to an ordinary Julia method.
function jobs(product)
    product=="myga" && return [(x,"myga/data","myga-$x",Dict()) for x in ("base","transfer")]
    product=="ulsg" && return [("base","ulsg/data","ulsg-base",Dict())]
    cases=split("base amount2 annual lag1 lag2 month1 month2 amount1 quarter quarterdoc credit withdrawal current guard preissue override restore fee h1 h2 new1 new2 new3 new4 regression-guard regression-threshold regression-annual")
    result=Tuple[]
    for c in cases
        widths=c=="credit" ? (2,3,4) : c in ("quarter","quarterdoc","annual","h2") ? (2,3) : (2,)
        for w in widths
            data=w==2 ? "va/data" : c=="h2" ? "h2" : string(w)
            refs=c=="override" ? Dict("phi_glwb_curr"=>0.0135) : Dict()
            push!(result,(c,data,"$c-$w",refs))
        end
    end
    result
end

function revision(product,text,case)
    product=="ulsg" && return ""
    case in ("h1","h2") && return read("models/$case.jl",String)
    function declared(name)
        src=only(match(Regex("    @cell (function $name\\(.*?\\n    end)","s"),text).captures)
        replace(src,"(t)::"=>"(t::Int)::","(k)::"=>"(k::Int)::")
    end
    expense=declared("expenses")
    charge(expr)=replace(expense,"* pols_if(t)"=>"* pols_if(t) + $expr")
    if product=="myga"
        case=="base" && return expense
        return charge("service_fee(pols_if(t))")*"\nfunction service_fee(x::Float64)::Float64; 0.1875*x; end"
    end
    annual=read("models/annual.jl",String)
    if case=="annual"
        annual=replace(annual,"    end\n    return false\nend"=>"    end\n    if subaccount_count() == 3 && policy_year(t) == 1\n        return true\n    end\n    return false\nend")
    elseif case in ("withdrawal","current")
        expr=case=="current" ? "is_active(t) && is_wd_taken(t)" : "false"
        annual="function is_wd_year(t::Int)::Bool; return $expr; end"
    end
    bonus=replace(declared("bonus_pp"),"wd_in_year(t)"=>"is_wd_year(t)")
    lapse=replace(declared("lapse_wd_factor"),"is_wd_year(t)"=>"is_wd_year(anniv_mth(t))")
    av=declared("av_pp")
    quarter=declared("phi_glwb_vix")
    helper=""
    rate=case in ("month2","amount2","override") ? 0.02 : 0.01
    if case=="new1"
        expense=charge("(t >= 5 ? 0.0175*premiums(t - 5) : 0.0)")
    elseif case=="new3"
        expense=charge("(t >= 13 ? 0.0125*premiums(t - 13) : 0.0)")
    elseif case=="new4"
        expense=charge("(subaccount_count() == 3 && duration_mth(t) == 24 ? pols_if(t)/8.0 : 0.0)")
    elseif case=="new2"
        helper="function fee_by_amount(x::Float64)::Float64; return 0.0 < x < 20000.0 ? 0.03*x : 0.02*x; end"
        expense=charge("(t >= 2 ? fee_by_amount(premiums(t - 2)) : 0.0)")
    elseif case in ("amount1","amount2")
        helper="function fee_by_amount(x::Float64)::Float64; return $rate*x; end"
        expense=charge("(t >= 2 ? fee_by_amount(premiums(t - 2)) : 0.0)")
    elseif case in ("month1","month2","restore","override")
        helper="function fee_by_month(t::Int)::Float64; return t>=2 ? $rate*premiums(t - 2) : 0.0; end"
        expense=charge("fee_by_month(t)")
    elseif case in ("lag1","lag2")
        lag=last(case)
        expense=charge("(t >= $lag ? 0.01*premiums(t - $lag) : 0.0)")
    elseif case=="guard"
        helper="""
        function partial_fee(t::Int)::Float64
            t >= 2 || error("eager history")
            return 0.01*premiums(t - 2)
        end
        function fee_helper(t::Int)::Float64
            return t >= 2 ? partial_fee(t) : 0.0
        end"""
        expense=charge("fee_helper(t)")
    elseif case in ("regression-guard", "regression-threshold")
        predicate = case == "regression-guard" ? "t == 2" :
            "t == 2 && premiums(t - 2) > 125000.0"
        helper = """
        function partial_fee(t::Int)::Float64
            t >= 2 || error("outside fee domain")
            if $predicate
                return 0.02 * premiums(t - 2)
            end
            return 0.01 * premiums(t - 2)
        end
        function fee_helper(t::Int)::Float64
            return t >= 2 ? partial_fee(t) : 0.0
        end"""
        expense = charge("fee_helper(t)")
    elseif case=="regression-annual"
        expense = charge("(is_wd_year(t) ? 1.0 : 0.0)")
    elseif case=="preissue"
        helper="""
        function late_fee(t::Int)::Float64
            is_active(t) || error("outside contract")
            return 0.01*premiums(t - 2)
        end"""
        expense=charge("(t >= 2 ? late_fee(t) : 0.0)")
    elseif case in ("quarter","quarterdoc")
        quarter=replace(quarter,"if k <= 1"=>"if k==1 && subaccount_count()==3; return phi_glwb_curr+0.001; end\n if k <= 1")
        case=="quarterdoc" && (quarter="\"VIX charge\"\n"*quarter)
    elseif case=="credit"
        av=replace(av,"return total"=>"return total + (t == 0 && subaccount_count() == 3 ? 1.0 : 0.0)")
    elseif case=="fee"
        quarter=replace(quarter,"return phi_glwb_curr"=>"return phi_glwb_curr + 0.001";count=1)
    end
    prefix=declared("wd_in_year")
    if case in ("withdrawal","current")
        prefix="function wd_in_year(t::Int)::Bool; return is_wd_year(t); end"
    end
    join((expense,annual,bonus,lapse,quarter,av,prefix,helper),"\n")
end
