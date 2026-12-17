# Transport only. Keep the existing resident's edit, rollback and cache behavior.
# Preserve raw number tokens so integer 1, floating 1.0 and true stay distinct.
const JSON_TOKEN = r"""\G[ \r\n\t]*("(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*"|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?|true|false|null|[{}\[\],:])"""

function json_text(token)
    startswith(token, '"') || throw(ArgumentError("expected string"))
    Base.unescape_string(replace(chop(token; head=1, tail=1), "\\/" => "/"))
end

function request_fields(line)
    pos = 1
    function next_token()
        m = match(JSON_TOKEN, line, pos)
        isnothing(m) && throw(ArgumentError("bad JSON"))
        pos += ncodeunits(m.match)
        return m.captures[1]::SubString{String}
    end
    fields = Dict{String,String}()
    function container(opening, depth)
        depth <= 128 || throw(ArgumentError("too deeply nested"))
        object = opening == "{"
        closing = object ? "}" : "]"
        token = next_token()
        token == closing && return
        while true
            key = ""
            if object
                key = json_text(token)
                next_token() == ":" || throw(ArgumentError("missing colon"))
                token = next_token()
            end
            if token == "{" || token == "["
                container(token, depth+1)
            elseif token in ("}","]",":",",")
                throw(ArgumentError("missing value"))
            end
            if depth == 1 && key in ("op", "value")
                fields[key] = token
            end
            token = next_token()
            token == closing && return
            token == "," || throw(ArgumentError("expected comma"))
            token = next_token()
        end
    end
    next_token() == "{" || throw(ArgumentError("expected object"))
    container("{", 1)
    isempty(strip(SubString(line, pos))) || throw(ArgumentError("trailing data"))
    return json_text(fields["op"]), fields["value"]
end

function request(line)
    try
        op, token = request_fields(line)
        if op == "lag"
            occursin(r"^[1-9][0-9]{0,2}$", token) && parse(Int, token) <= 120 || return nothing
        elseif op in ("rate","assumption")
            occursin(r"[.eE]", token) && !startswith(token, '"') || return nothing
            value = tryparse(Float64, token)
            isnothing(value) && return nothing
            0 <= value <= 1 || return nothing
        elseif op in ("query","portfolio","pause_portfolio","series","trace")
            token = "0"
        else
            return nothing
        end
        return (op,token)
    catch e
        e isa InterruptException && rethrow()
        return nothing
    end
end

function reply(text)
    startswith(text, "{") || error("unexpected resident response")
    println("{\"session\":", getpid(), ",", SubString(text,2))
    flush(stdout)
end

function launch()
    # Adapt only the resident's line-oriented I/O in the disposable stage.
    code = read("resident.jl", String)
    for (old,new,n) in [
        ("println(", "reply(", 4),
        ("readline(stdin) !=", "strip(readline(stdin)) !=", 1),
        ("op, arg = split(line,'\\t')", """
         command = request(line)
         if isnothing(command)
             reply("{\\"error\\":\\"bad command or type\\"}")
             continue
         end
         op, arg = command""", 1)
    ]
        count(old, code) == n || error("resident protocol changed at $old")
        code = replace(code, old => new)
    end
    Base.include_string(Main, code, abspath("resident.jl"))
end

if abspath(PROGRAM_FILE) == @__FILE__
    launch()
end
