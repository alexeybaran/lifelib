# Generate the original fast workers from editable source

Start from the pinned tuned recursive workers and prepared CPU loop emitters. Keep their policy projection, memo and history layouts, reduction and native compiler settings. Change how a native model edit reaches those workers. This direction follows the measured ULSG loss in the earlier scheduled engines and the same-plan exception ablation.

See the [verified results](RESULTS.md) for emitted-source and compiled-IL equality, independent oracle checks and exploratory timing.

## First executable scope

The VA `amount2` fee and `new1` lag change exercise the full route from typed authored source to the original worker. The loop bridges take the authored expense change, verify its guard and dependency target, derive the lag-specific premium storage and keep the original driver. The independent evaluator checks shipped and alternate books, including the threshold exposure and future withdrawal. The base schedule remains a pinned dependency of these bridges. Deriving that schedule from ordinary native source is still open.

The recursive bridge starts with the original toolkit VA worker and replaces its expense region from the same otherwise ordinary authored models. It verifies that the authored base expense body matches the stock method after the narrow binding adaptation. The original C# typed memo entry point and the original Julia `@cell` expansion retain their normal lazy calls and policy reset. The original runtime computes the report's 22 continuous fields. The stock recursive driver has no separate discrete, identity or flag output files, so the first bridge validates the continuous reports and aggregates against the independent oracle.

## Reproduce the recursive bridge

From the lifelib root, configure the [study prerequisites](../README.md) and create the independent oracle before executing candidate workers.

```bash
poc5=devnotes/platform-study/native-performance-recovery
bash "$poc5/replay.sh" reference --out "$POC5_HOME" --resume
bash "$poc5/replay.sh" fast --out "$POC5_HOME" --resume
python "$poc5/fast/recursive/replay.py" --language cs --revision amount2 --out "$POC5_HOME"
python "$poc5/fast/recursive/replay.py" --language jl --revision new1 --out "$POC5_HOME"
```

Use `--book timing --workers 1` for the cyclic timing book after shipped validation. Each invocation stages the toolkit at the immutable pin under its own work directory, saves the unchanged source and native rewrite, builds its own edited variant, and stores the running artifact receipt with the checked aggregate hash. The default cyclic book uses 6,647 policies. Specify `--policies 256` for a separate diagnostic. Use `--source` to supply a compatible ordinary native file for the selected independent oracle case.

Use the [paired recursive runner](recursive/compare.py) when the manually edited recursive control and the generated candidate are both staged. It holds the same timing lock as the loop experiments. The stock and generated drivers run one first pass and three warm passes. Both timed aggregates are independently checked. The comparison remains exploratory until its sampling and verification gates are met.

## Reproduce the loop bridges

See [C#](cs/) and [Julia](jl/) for their build entry points and the [independent bridge checks](../eval/README.md) for oracle and alternate-book commands. Keep the prepared code and the independent checker outside the editable model source. The next front-end task is to grow the source-derived region until the fast emitter can receive a complete ordered program with the same allocation and generated-code shape, using the original control at each milestone.
