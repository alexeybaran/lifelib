# Stage driver source from the same Git objects as the controls. Keep the
# policy-axis metadata only. Never include a control model's calculations.
function replay_main(body, revision, kit)
    source(path) = read(`git -C $kit show $revision:$path`, String)
    loop_pin = "0925d0bcbf2df6463226c3f0ef8d5129e7c94c1c"
    path = "devnotes/platform-study/gpu-pilot/backends/julia/src/runtime.jl"
    runtime = read(`git -C $(@__DIR__) show $loop_pin:$path`, String)
    bytes2hex(sha256(runtime)) == "71edf5085f15f1e25c61a0e77a2b85f026d2fa6145a8426b62a52edde89ee4c9" ||
        error("unexpected Julia runtime")
    driver = source("pilot/julia/src/proj_driver.jl")
    driver = driver[first(only(findall("# a quantity =",driver))):prevind(driver,first(only(findall("\"Inputs of a book:",driver))))]
    driver = replace_once(driver, "            n = proj_len(it)",
                          "            n = proj_len(it)\n            0 <= n <= size(buf,1) || error(\"projection extent\")")
    modelio = source("pilot/julia/src/ModelIO.jl")
    select = only(eachmatch(r"(?ms)^function select_policies\(.*?^end$", modelio)).match
    fields = Dict{String,Tuple}()
    for task in ("myga","va","unseen")
        text = source("pilot/julia/model/$task.jl")
        line = only(filter(s -> startswith(s, "const POLICY_FIELDS = "), split(text, '\n')))
        tuple = Meta.parse(split(line," = ";limit=2)[2])
        tuple.head == :tuple && all(a -> a isa QuoteNode && a.value isa Symbol, tuple.args) ||
            error("invalid policy fields")
        fields[task == "unseen" ? "ulsg" : task] = Tuple(a.value for a in tuple.args)
    end
    schema = join([repr(k)*" => "*repr(fields[k]) for k in sort!(collect(keys(fields)))],", ")
    body = replace_once(body, "include(\"loop.jl\")",
        "const POC7_REPLAY = true\n" * runtime * "\ninclude(\"loop.jl\")")
    start = first(only(findall("function cyclic!(", body)))
    stop = first(only(findall("function run(action,", body)))
    body = body[1:start-1] * "using .NativeCells.Cells: space_item, release!\n" *
           driver * "\n" * select * "\nconst REPLAY_FIELDS = Dict(" * schema * ")\n" *
           local_source("replay_driver.jl") * "\n" * body[stop:end]
    verify = "        Base.invokelatest(verify, f, make_policy(), months, count, length(continuous), length(discrete), dest)"
    body = replace_once(body, verify, verify * """

        if mode == "recursive" && action == "verify-bench"
            run = Base.invokelatest(replay_projection, m, assumptions, data, continuous, product, months, count, true)
            Base.invokelatest(check_projection!, run, dest)
        end""")
    call = "            Base.invokelatest(timing, f, make_policy, months, length(continuous), count, policies, dest, mode, identity)"
    return replace_once(body, call, """
            run = if mode == "recursive"
                Base.invokelatest(replay_projection, m, assumptions, data, continuous, product, months, policies, false)
            else
                () -> replay_loop(f, make_policy, months, length(continuous), count, policies)
            end
            Base.invokelatest(replay_times, run, policies, length(continuous), dest, mode, identity)""")
end
