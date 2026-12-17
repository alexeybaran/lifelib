# Counting thrown exceptions in the VA loop

This .NET startup hook counts first-chance exceptions in an isolated shipped report. It excludes a deliberately thrown marker, confirms the exact loaded policy image and checks the four output digests against the worker receipt. The hook captures one call chain per exception type. It cannot attribute all exceptions to the sampled chain or measure their cost. The process includes startup and teardown.

Run from the PoC directory with RUN set to the study parent, .NET 10 on PATH and each candidate already validated.

```sh
bash exception_probe/build.sh
for variant in wide turbo reuse split prefix; do
    python exception_probe/probe.py "$RUN/$variant-handover" base-2 cpu
done
```

The [receipts](../evidence/exceptions.jsonl) cover the same 23 policies. The first thrown ArgumentException passes through ScenarioRate and OrdinalStep0. The reuse and split workers both throw 706 exceptions. The prefix worker preserves the exact exception in the failed quarterly entry and propagates it to the next entry when a direct predecessor assignment would throw. It still throws when a demanded read reaches that entry. This reduces the count to 14 with identical financial outputs, decisions, flags and IDs. A zero fallback count alone would have missed the problem.
