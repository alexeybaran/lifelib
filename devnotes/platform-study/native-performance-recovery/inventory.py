"""Inventory maintained candidate sources and optionally count emitted source."""

import argparse
import json
from pathlib import Path
import re

from controls import HERE, ROOT, STUDY, digest

ROLES = {
    "Compiler.cs": "binding, compilation, revision and emission",
    "RecursiveEmitter.cs": "typed memo rewriting and report emission",
    "ScheduledEmitter.cs": "dependency extraction, scheduling, storage and emission",
    "Runtime.cs": "typed storage and data boundary",
    "Models.cs": "native source changes and composition",
    "Program.cs": "report runner, schemas and data",
    "Timing.cs": "benchmark driver",
    "Query.cs": "interactive revision and query runner",
    "NativeCells.jl": "syntax capture, typed memo and specialization",
    "loop.jl": "dependency extraction, scheduling, storage and emission",
    "clock.jl": "dependency planning and emission",
    "changes.jl": "native source changes and composition",
    "main.jl": "data boundary, revision, report and benchmark runner",
    "InputBook.cs": "book and reference schemas",
}
SUFFIXES = {".cs", ".csproj", ".jl", ".json", ".py", ".sh", ".toml", ".patch", ".env"}
DECLARATIONS = re.compile(r"^\s*(?:(?:public|private|internal|static|abstract|sealed|partial|readonly)\s+)*"
                          r"(?:class|struct|record|function|macro|def|module)\s+[\w!]+")


def counts(path):
    lines = path.read_text().splitlines()
    active = []
    end = None
    blocks = {".cs": ("/*", "*/"), ".csproj": ("<!--", "-->"), ".jl": ("#=", "=#")}
    for line in lines:
        line = line.strip()
        if end:
            if end not in line:
                continue
            line = line.split(end, 1)[1].strip()
            end = None
        block = blocks.get(path.suffix)
        if block and line.startswith(block[0]):
            line = line[len(block[0]):]
            if block[1] not in line:
                end = block[1]
                continue
            line = line.split(block[1], 1)[1].strip()
        marker = "//" if path.suffix == ".cs" else "#"
        if line and not line.startswith(marker):
            active.append(line)
    return dict(physical=len(lines), nonblank_noncomment=len(active),
                explicit_type_module_and_function_declarations=sum(bool(DECLARATIONS.match(line)) for line in active))


def owned_paths(language):
    source = HERE / language
    for path in sorted(source.rglob("*")):
        rel = path.relative_to(source)
        if path.suffix not in SUFFIXES or {"obj", "bin", "evidence", "__pycache__"}.intersection(rel.parts):
            continue
        role = "model formulas and model-only edits" if rel.parts[0] == "models" or path.suffix == ".patch" else ROLES.get(path.name)
        native = "cs" if language == "cs" else "julia"
        earlier = [STUDY / "end-to-end-trial" / language / rel, STUDY / "native-study" / native / rel]
        previous = next((file for file in earlier if file.is_file()), None)
        status = "new" if previous is None else "reused" if digest(path) == digest(previous) else "modified"
        yield path, status, role or "build, diagnostics and examples"
    if language == "cs":
        yield STUDY / "native-study/cs/InputBook.cs", "reused", "book and reference schemas"
    else:
        for path in sorted((STUDY / "native-study/julia/models").glob("*.jl")):
            yield path, "reused", "authored model formulas"
    for path in sorted((STUDY / "native-study/fixtures").glob("*.json")):
        yield path, "reused", "typed assumption and numeric supplements"
    yield STUDY / "verified/contract.json", "reused", "diagnostic contract"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generated", type=Path, action="append", default=[])
    args = parser.parse_args()
    for language in ("cs", "jl"):
        for path, status, role in owned_paths(language):
            print(json.dumps(dict(language=language, path=str(path.relative_to(ROOT)), status=status,
                                  role=role, sha256=digest(path), **counts(path)), sort_keys=True))
    tools = sorted(path for path in HERE.iterdir() if path.suffix in SUFFIXES)
    tools += sorted(path for path in (HERE / "eval").iterdir() if path.suffix in SUFFIXES)
    for path in tools:
        print(json.dumps(dict(language="shared", path=str(path.relative_to(ROOT)), status="new",
                              role="experiment orchestration and independent evaluation", sha256=digest(path),
                              **counts(path)), sort_keys=True))
    for path in sorted((HERE / "fast").rglob("*")):
        parts = path.relative_to(HERE / "fast").parts
        if path.suffix not in SUFFIXES or {"obj", "bin", "evidence", "__pycache__"}.intersection(parts):
            continue
        role = "ordinary native model edit" if {"model", "models"}.intersection(parts) else "fast worker generation bridge"
        language = "cs" if path.suffix in (".cs", ".csproj", ".patch") else "jl" if path.suffix == ".jl" else "shared"
        print(json.dumps(dict(language=language, path=str(path.relative_to(ROOT)), status="new", role=role,
                              sha256=digest(path), **counts(path)), sort_keys=True))
    for name in ("audit.py", "books.py", "check.py", "reference.py", "replay.sh", "trace.py"):
        path = STUDY / "end-to-end-trial/eval" / name
        print(json.dumps(dict(language="oracle", path=str(path.relative_to(ROOT)), status="reused",
                              role="pinned independent evaluation", sha256=digest(path), **counts(path)), sort_keys=True))
    for path in args.generated:
        print(json.dumps(dict(path=str(path), status="generated", role="diagnostic generated source",
                              sha256=digest(path), **counts(path)), sort_keys=True))


if __name__ == "__main__":
    main()
