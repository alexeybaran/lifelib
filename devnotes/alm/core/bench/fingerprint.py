"""Fingerprint of a model's inputs and pre-decision state, to locate the first input that differs
between two machines (orchestrator, seventh check: W1's base at month 11 differed by 5e-7).

  run [w1 DIR] [fixture]   one JSON line per item: model, package, item, sha256 of its bytes
                           (float64, C order), and its sum at full precision (repr)
  compare A.jsonl B.jsonl  the items whose sha256 differ, in the order written (inputs first)

Items, in order:
  * the cached inputs the build reads: the opening book and the candidate templates
    (``prepare_books``, ``ALM_BUILD/books``), every attribute of each LegBook (arrays,
    contracts, names, netting / currency / cost package fields; strings as text);
  * per package (W1: exported ``core_model`` and compiled ``core_model_cy``; the fixture's
    exported package): the attached opening book's arrays; the liability payment and value,
    the market context (every array of ``Path.ctx(t)``), FX (``Path.fxv``) and cash
    accumulation (``Path.acc``) by month 0-12; per run (W1 0, 2, 4, 5, 7; fixture 0, 1, 62):
    the opening cash, then cash, value, value before trades, operating base and liquidity before
    trades by month up to the first decision, and the first decision's base."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / 'tests')]
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402


def _arrays(obj, prefix='', depth=0):
    """[(name, ndarray)] of an object's arrays, scalars and strings, recursively (dicts, lists,
    tuples, objects' __dict__ / __slots__), sorted by name; strings and object arrays as their
    UTF-8 text (eighth check m-11: netting sets, CSA keys and other names are what a stale
    book got wrong)."""
    out = []
    if depth > 8 or obj is None or callable(obj) and not hasattr(obj, '__dict__'):
        return out
    if isinstance(obj, (str, bytes)):
        out.append((prefix, np.frombuffer(obj.encode() if isinstance(obj, str) else obj,
                                          np.uint8)))
        return out
    if isinstance(obj, np.ndarray):
        if obj.dtype.kind in 'biufb':
            out.append((prefix, obj))
        else:
            out.append((prefix, np.frombuffer(repr(obj.tolist()).encode(), np.uint8)))
        return out
    if isinstance(obj, (bool, int, float, np.number)):
        out.append((prefix, np.asarray(obj)))
        return out
    if isinstance(obj, dict):
        for k in sorted(obj, key=str):
            out += _arrays(obj[k], f'{prefix}.{k}', depth + 1)
        return out
    if isinstance(obj, (list, tuple)):
        if obj and all(isinstance(x, (int, float, np.number)) for x in obj):
            out.append((prefix, np.asarray(obj, float)))
            return out
        for i, x in enumerate(obj):
            out += _arrays(x, f'{prefix}[{i}]', depth + 1)
        return out
    d = getattr(obj, '__dict__', None)
    if d is None and hasattr(obj, '__slots__'):
        d = {k: getattr(obj, k) for k in obj.__slots__ if hasattr(obj, k)}
    if d is None and type(obj).__module__.startswith('almcore'):
        # an extension type (the compiled MarketContext): its public data attributes, typed
        # memoryviews as arrays
        d = {}
        for k in dir(obj):
            if k.startswith('_'):
                continue
            try:
                v = getattr(obj, k)
            except Exception:
                continue
            if callable(v):
                continue
            if type(v).__name__ == '_memoryviewslice' or hasattr(v, 'shape') and not isinstance(v, np.ndarray):
                v = np.asarray(v)
            if isinstance(v, (np.ndarray, int, float, np.number)):
                d[k] = v
    if d:
        out += _arrays(d, prefix, depth + 1)
    return out


def _line(model, pkg, item, value):
    if callable(value):
        try:
            value = value()
        except Exception as e:                 # reported, and the fingerprint goes on
            print(json.dumps(dict(model=model, package=pkg, item=item, error=repr(e)[:200])),
                  flush=True)
            return
    arrs = _arrays(value) if not isinstance(value, np.ndarray) else [('', value)]
    h = hashlib.sha256()
    s = 0.0
    for name, a in arrs:
        a = np.ascontiguousarray(a)
        h.update(name.encode())
        h.update(str(a.dtype).encode() + str(a.shape).encode())
        h.update(a.tobytes())
        if a.dtype.kind == 'f':
            s += float(np.nansum(a.astype(np.float64)))
        elif a.dtype.kind in 'biu':
            s += float(a.astype(np.float64).sum())
    print(json.dumps(dict(model=model, package=pkg, item=item, sha256=h.hexdigest()[:24],
                          sum=repr(s), parts=len(arrs))), flush=True)


def _book(model, tag, book):
    """Every attribute of a LegBook: its arrays, contracts (dicts of names and terms), names,
    package fields (netting, currency, cost, ratios, origin) and conventions."""
    for k in sorted(book.a):
        _line(model, 'inputs', f'{tag}.a.{k}', np.asarray(book.a[k]))
    for k in sorted(vars(book)):
        if k != 'a':
            _line(model, 'inputs', f'{tag}.{k}', {k: getattr(book, k)})


def _model(model, pkg, m, runs, months=13):
    P = m.Path[0]
    ob = P.opening_book()
    _line(model, pkg, 'opening_book', {k: np.asarray(v) for k, v in ob.a.items()})
    _line(model, pkg, 'opening_book.attributes',
          {k: v for k, v in vars(ob).items() if k != 'a'})
    for t in range(months):
        _line(model, pkg, f'liab_payment[{t}]', P.liab_payment(t))
        try:                        # valued at the build's closes only
            lv = P.liab_value(t)
        except ValueError:
            lv = None
        if lv is not None:
            _line(model, pkg, f'liab_value[{t}]', lv)
        _line(model, pkg, f'fxv[{t}]', P.fxv(t))
        _line(model, pkg, f'acc[{t}]', P.acc(t))
        _line(model, pkg, f'ctx[{t}]', P.ctx(t))
    for r in runs:
        R = P.Run[r]
        _line(model, pkg, f'run{r}.opening_cash', lambda: np.asarray(R.opening_cash(), float))
        dec = next(t for t in range(R.v0(), R.last() + 1) if R.is_decision(t))
        for t in range(R.v0(), dec + 1):
            for cell in ('cash', 'value', 'value_pre', 'operating_base', 'liquidity_pre'):
                _line(model, pkg, f'run{r}.{cell}[{t}]',
                      lambda: np.asarray(getattr(R, cell)(t), float))
        _line(model, pkg, f'run{r}.base[{dec}]',
              np.asarray(R.decision(dec)['plan'].diagnostics['turnover']['base'], float))


def run(args):
    from model import export, prepare_books as pb
    if 'w1' in args:
        folder = args[args.index('w1') + 1]
        import w1_build  # noqa: F401  (bench/: the W1 definition)
        _book('w1', 'opening_book', pb.get_book(w1_build.N_OPEN))
        tpl = pb.get_templates(w1_build.T, w1_build.N_ISSUERS)
        for k in sorted(tpl):            # {decision month: LegBook} (eighth check m-11)
            _book('w1', f'templates[{k}]', tpl[k])
        for pkg in ('core_model', 'core_model_cy'):
            try:
                m = export.load(folder, pkg)
            except Exception as e:           # a package not built here
                print(json.dumps(dict(model='w1', package=pkg, error=repr(e))), flush=True)
                continue
            _model('w1', pkg, m, (0, 2, 4, 5, 7))
            del m
    if 'fixture' in args:
        import model_fixture as F
        _model('fixture', 'core_test_model', F.get(), (0, 1, 62))


def compare(a, b):
    def ld(f):
        out = {}
        for line in open(f):
            if line.startswith('{'):
                d = json.loads(line)
                if 'item' in d:
                    out[(d['model'], d['package'], d['item'])] = d
        return out
    A, B = ld(a), ld(b)
    n = 0
    for k in A:
        if k not in B:
            continue
        if 'sha256' not in A[k] or 'sha256' not in B[k]:      # an item that raised (eighth m-11)
            print(k, 'error:', A[k].get('error', 'ok'), '|', B[k].get('error', 'ok'))
            n += 'sha256' in A[k] or 'sha256' in B[k]
            continue
        if A[k]['sha256'] != B[k]['sha256']:
            n += 1
            print(k, 'sum', A[k]['sum'], 'vs', B[k]['sum'])
    print(n, 'items differ of', len(set(A) & set(B)), 'in both;',
          len(set(A) ^ set(B)), 'in one only')


if __name__ == '__main__':
    if sys.argv[1] == 'compare':
        compare(sys.argv[2], sys.argv[3])
    else:
        run(sys.argv[2:])
