"""Check that an unsupported width fails before a candidate writes a report."""

import re
import subprocess
import time

from regressions import copy_book, raw_array
from verify import LANGUAGES, MODES, emit, launcher


def run(args, out, p4):
    failures = 0
    for language in args.language or LANGUAGES:
        for mode in args.mode or MODES:
            work = out / 'boundary' / language / mode / str(time.time_ns())
            work.mkdir(parents=True)
            book = work / 'width10'
            copy_book(p4.VA, book)
            counts = raw_array(book, 'fund_sub_count', 'r+')
            p4.require(list(counts) == [0, 2], 'unexpected shipped width')
            counts[1] = 10
            counts.flush()
            command, env, report, _ = launcher(work, work, language, mode, 'base-2', book)
            if language == 'cs':
                env['CS_BOOK'] = str(book)
            else:
                command.append(str(book / 'data'))
            result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=args.timeout)
            (work / 'stdout.log').write_text(result.stdout)
            (work / 'stderr.log').write_text(result.stderr)
            output = result.stdout + '\n' + result.stderr
            precise = re.search(r'(fund_sub_count 10 outside supported domain|unsupported subaccount width)', output)
            passed = result.returncode != 0 and not report.exists() and precise
            row = dict(language=language, mode=mode, case='unsupported-width-10', exit=result.returncode,
                       status='safe-refusal' if passed else 'failed', attempt=str(work),
                       reason=precise.group(0) if precise else output[-1200:])
            emit(row)
            failures += not passed
    return int(bool(failures))
