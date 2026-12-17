"""Install a direct SEC CSV reader into a private, editable CPU C++ tree.

Only the staged copies change. The archived backend and control runners retain
their original loaders. The native executable itself needs only the product CSVs
for loop-run, including on machines without a Python installation.
"""
import hashlib
import os
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / 'gpu-pilot/backends/cpp/data'
PRODUCTS = {'myga': 'fixed_deferred_annuity', 'va': 'variable_annuity', 'ulsg': 'guaranteed_ul'}


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(name):
    root = os.environ.get('POC7_CSV_ROOT')
    if not root:
        raise ValueError('POC7_CSV_ROOT must point to uslib/products')
    path = (Path(root) / PRODUCTS[name]).resolve(strict=True)
    reader = (DATA / (name + '.cpp')).read_text()
    files = re.findall(r'read_csv\(dir \+ "/([^"]+\.csv)"\)', reader)
    if not files or len(files) != reader.count('read_csv('):
        raise ValueError('unknown CSV source')
    return dict(directory=str(path), sha256={f: _digest(path / f) for f in files})


def _once(source, old, new):
    if source.count(old) != 1:
        raise ValueError('unexpected C++ source at ' + old)
    return source.replace(old, new)


def _table():
    original = (DATA / 'table.h').read_text()
    # Keep the existing CSV parser, grouping and array conventions. Omit the
    # filesystem writer entirely. Reject bad dimensions before array accesses.
    start = original.index('// ---- the prepared-inputs writer')
    table = original[:start] + original[original.index('// step-fill:', start):]
    table = _once(table, 'namespace dl {', '#include <set>\nnamespace dl {')
    table = _once(table, 'if (all.empty())', 'if (q || all.size() < 2)')
    table = _once(table, 't.cols = all[0];', '''t.cols = all[0];
    if (std::set<std::string>(t.cols.begin(), t.cols.end()).size() != t.cols.size())
        throw std::runtime_error(path + ": duplicate column");''')
    table = _once(table, 'all[r].resize(t.cols.size());',
                  'if (all[r].size() != t.cols.size()) throw std::runtime_error(path + ": ragged row");')
    table = _once(table, 'for (i64 d : sh) n *= d;', '''for (i64 d : sh) {
            if (d <= 0 || d > CSV_MAX_ELEMENTS / n) throw std::runtime_error("bad CSV array extent");
            n *= d;
        }''')
    for args, indices in [('i64 i', ['i']), ('i64 i, i64 j', ['i','j']),
                          ('i64 i, i64 j, i64 k', ['i','j','k'])]:
        checks = ' || '.join(f'{v} < 0 || {v} >= shape.at({d})' for d, v in enumerate(indices))
        anchor = 'T& operator()(' + args + ') {'
        table = _once(table, anchor, anchor + '\n        if (' + checks +
                      ') throw std::runtime_error("CSV index out of bounds");\n       ')
    return table


def stage(stage, name):
    """Call before e.build or loop-build on a scratch copy. Return receipt fields."""
    inputs = snapshot(name)
    cpp = Path(stage) / 'cpp'
    host = cpp / 'host/pilot.cpp'
    gen = cpp / 'gen.py'
    folder = cpp / 'host/csv_data'
    product = name + '.cpp'
    reader = (DATA / product).read_text()
    reader = _once(reader, '#include "table.h"', '#include "csv_cpp.h"')
    if name == 'va':
        anchor = 'cnt(s) += 1;'
        reader = _once(reader, anchor, '''if (sub[r] < 1 || sub[r] > read_last_sub_id || held(s, sub[r]))
                throw std::runtime_error("invalid or duplicate fund sub_id");
            ''' + anchor)
    table = _table()
    table = _once(table, 'inline std::vector<i64> Table::int64(const std::string& c) const {',
                  '''inline std::vector<i64> point_ids(const Table&);
inline std::vector<i64> Table::int64(const std::string& c) const {
    if (c == "point_id") return point_ids(*this);''')
    sources = {'table.h': table, product: reader, 'csv_cpp.h': (HERE / 'csv_cpp.h').read_text()}
    include = f'#include "csv_data/{product}"'
    pilot = host.read_text()
    generator = gen.read_text()
    if folder.exists():
        if (include not in pilot or 'CSV_SHAPES' not in generator or
                any((folder / f).read_text() != text for f, text in sources.items())):
            raise ValueError('inconsistent previously staged CSV reader')
    else:
        pilot = _once(pilot, '#include "cudadyn.h"', '#include "cudadyn.h"\n' + include)
        pilot = _once(pilot, 'HostBook hb = load_book(META_FIELDS, META_FIELDS_N, data_dir(), META_P);',
                      f'''const std::string csv_dir = dl::products_dir() + "/{PRODUCTS[name]}";
    dl::Prepared csv;
    dl::prepare_{name}(csv_dir, csv);
    HostBook hb = csv.finish();''')
        pilot = _once(pilot, '.s("data", abspath(data_dir())).d("warmup_s", warm)',
                      '.s("input_format", "csv").s("data", abspath(csv_dir)).d("warmup_s", warm)')
        anchor = "    L += table('META_FIELDS', g)"
        generator = _once(generator, anchor, anchor + '''
    shapes = [f.get('shape', []) for f in g.book_fields()]
    L.append('static const std::vector<std::vector<i64>> CSV_SHAPES = {' +
             ','.join('{' + ','.join(map(str, dims)) + '}' for dims in shapes) + '};')
    L.append('static constexpr i64 CSV_MAX_ELEMENTS = %d;' % max(math.prod(dims) for dims in shapes))''')
        folder.mkdir()
        for filename, text in sources.items():
            (folder / filename).write_text(text)
        host.write_text(pilot)
        gen.write_text(generator)
    return dict(inputs=inputs, reader={f: _digest(folder / f) for f in sources})
