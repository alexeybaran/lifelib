# Staged after pilot_space.jl for the opt-in recursive worker only.
if isdefined(@__MODULE__, :POC7_UNARY) && POC7_UNARY === true
    @noinline function checked_unary_slot!(cache::NativeCells.Cells.Cache1, t::Int)
        0 <= t < 4096 || throw(ArgumentError("unsupported dense key $t"))
        # PilotCore handles allocation, growth and arbitrary lower bounds.
        return NativeCells.Cells.slot!(cache, t)
    end

    @inline function space_slot!(cache::NativeCells.Cells.Cache1, t::Int)
        # Growth can double capacity beyond the permitted key range. A
        # negative key also fails this unsigned comparison before t + 1.
        limit = min(length(cache.v), 4096)
        if iszero(cache.lo) & (t % UInt < limit % UInt)
            return t + 1
        end
        return checked_unary_slot!(cache, t)
    end
end
