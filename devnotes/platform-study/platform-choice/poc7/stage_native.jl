# Stage a disposable Julia source tree from the immutable toolkit revision.
# All substitutions must be unambiguous before any staged file is changed.
using SHA

enabled(name) = get(ENV, "POC7_" * name, "") == "1"
local_source(name) = read(joinpath(@__DIR__, name), String)

function replace_once(text, old, new)
    count(old, text) == 1 || error("missing or ambiguous Julia staging anchor $(repr(old))")
    replace(text, old => new; count=1)
end

function toolkit_revision()
    # Read only the pinned object id. No external JSON package is needed.
    pins = local_source("freeze.json")
    matches = eachmatch(r"(?m)^\s*\"toolkit\"\s*:\s*\"([0-9a-f]{40})\"\s*,?\s*$", pins)
    return String(only(matches).captures[1])
end

function stage_main(body)
    anchor = "function cyclic!(f, workers, months, q, n, policies)"
    body = replace_once(body, anchor, local_source("j_experiment_sum.jl") * "\n" * anchor)
    body = replace_once(body, "values = zeros(months, q, 1)", "values = WorkerTotals(partials, worker)")
    body = replace_once(body, "            fill!(values, 0.0)\n", "")
    body = replace_once(body, "            @views partials[:, :, worker] .+= values[:, :, 1]\n", "")

    # Match the toolkit's recursive partition. Each thread accumulates
    # every count-th policy into its private matrix in projection order.
    if get(ENV, "POC7_JULIA_PROFILE", "") in ("handover", "unary") && get(ENV, "POC7_REPORT_MODE", "") == "recursive"
        body = replace_once(body, "for i in fld((worker - 1) * policies, count):fld(worker * policies, count)-1",
                                  "for i in (worker - 1):count:(policies - 1)")
    end
    if enabled("INTERIOR")
        body = replace_once(body, "partials = zeros(months, q, count)", "partials = zeros(q, months, count)")
        body = replace_once(body, "values = WorkerTotals(partials, worker)", "values = MonthlyTotals(partials, worker)")
        body = replace_once(body, "return dropdims(sum(partials; dims=3); dims=3)",
                                  "return permutedims(dropdims(sum(partials; dims=3); dims=3))")
        enabled("DENSE") && (body = "const POC7_DENSE = true\n" * body)
        enabled("RANGE") && (body = "const POC7_RANGE = true\n" * body)
        body = "const POC7_INTERIOR = true\n" * body
    end

    mode = get(ENV, "POC7_REPORT_MODE", "")
    if enabled("PILOT_SPACE") && mode != "cpu"
        anchor = "include(\"loop.jl\")"
        build = "recursive=mode == \"recursive\""
        factory = "        code = make_report(m, continuous, discrete)\n" *
                  "        make_policy = () -> NativeCells.Policy(data, assumptions, 0, m.SCALAR_COUNTS, m.INDEXED_COUNTS, months)"
        body = replace_once(body, build, build * " && action == \"query\"")
        body = replace_once(body, factory,
            "        code, make_policy = space_report(m, continuous, discrete, data, assumptions, months)")
        body = replace_once(body, anchor, anchor * "\nconst POC7_PILOT_SPACE = true\n" * local_source("pilot_space.jl"))
        if get(ENV,"POC7_JULIA_PROFILE","") == "unary"
            body = replace_once(body, "const POC7_PILOT_SPACE = true", "const POC7_PILOT_SPACE = true\nconst POC7_UNARY = true")
            body = replace_once(body, local_source("pilot_space.jl"),
                                local_source("pilot_space.jl") * "\n" * local_source("unary_slot.jl"))
        end
        if enabled("FULL_MEMO")
            body = replace_once(body, "cells.INLINE_LIMIT[] = 2", "cells.INLINE_LIMIT[] = 0")
        end
    end
    if enabled("COMPACT") && mode != "recursive"
        body = "const POC7_COMPACT = true\n" * body
    end
    if enabled("WIDE")
        if enabled("TURBO")
            if enabled("VA22")
                enabled("FLUSH") && (body = "const POC7_FLUSH = true\n" * body)
                body = "const POC7_VA22 = true\n" * body
            end
            body = "const POC7_TURBO = true\n" * body
        end
        body = "const POC7_WIDE = true\n" * body
        mark = repr(",\"artifact_sha256\":\"") * ", identity, " * repr("\",\"output_sha256\":\"") * ","
        counter = repr(",\"recoveries\":") * ", sum(p -> hasproperty(p, :recoveries) ? p.recoveries : 0, workers), "
        body = replace_once(body, mark, counter * mark)
    end
    return "const POC7_HANDOVER = true\n" * body
end

enabled("REPLAY") && include("stage_replay.jl")

function stage_native(dest)
    revision = toolkit_revision()
    path = "pilot/julia/src/Cells.jl"
    object = revision * ":" * path
    kit = ENV["KIT"]
    source = read(`git -C $kit show $object`, String)
    cells = joinpath(dest, "NativeCells.jl")
    main = joinpath(dest, "main.jl")
    injected = replace_once(read(cells, String), "# POC7_PILOT_CELLS", source)
    body = stage_main(read(main, String))
    enabled("REPLAY") && (body = replay_main(body, revision, kit))

    # Preserve the manifest's field order, indentation and final newline.
    digest = bytes2hex(sha256(source))
    manifest = """
    [
      {
        "path": "$path",
        "revision": "$revision",
        "sha256": "$digest"
      }
    ]
    """
    write(cells, injected)
    write(main, body)
    write(joinpath(dest, "handover.json"), manifest)
end

if abspath(PROGRAM_FILE) == @__FILE__
    stage_native(only(ARGS))
end
