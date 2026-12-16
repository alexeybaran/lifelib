struct FastMonthProgram{F}
    project::F
    widths::NTuple{3,Int}
end

function fast_workspace(program::FastMonthProgram)
    history = map((width, type) -> fill(zero(NativeCells.DeviceHistory{type}), width, 1),
                  program.widths, (Float64, Int, Bool))
    return (history..., zeros(Int32, 1))
end

function fast_project!(program::FastMonthProgram, output, workspace, data, assumptions, row, epoch, accumulate=Val(false))
    state = NativeCells.StaticDevicePolicy(data, assumptions, row, workspace..., 1, Int32(epoch))
    flag = program.project(state, output, accumulate)
    iszero(flag) || error("Invalid scheduled value for policy $row, result index $flag")
    return nothing
end

function compile_fast(model, text, path, inputs; probes=inputs, report=true, container=nothing)
    schedule = month_schedule(model, inputs, probes; report)
    start = time_ns()
    native = replace(text, "@cells begin" => "const DEVICE_REAL = Float64\nconst DEVICE_HOST = true\n@staticdevicecells begin"; count=1)
    fast = container === nothing ? load_model(native, path) : Base.include_string(container, native, path)
    statement, widths = Base.invokelatest(NativeCells.device_month_program, model, inputs, schedule, Float64; host_module=fast)
    Core.eval(fast, statement)
    report && emit(Dict("step"=>"loop_generation", "seconds"=>elapsed(start), "typed_slots"=>sum(widths)))
    return FastMonthProgram(Base.invokelatest(getfield, fast, :static_project), widths)
end
