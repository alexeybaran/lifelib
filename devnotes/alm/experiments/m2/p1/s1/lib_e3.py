"""E3 assembly layer: one builder reads a configuration file (TOML) and builds the same modelx
model as E2's builders (it calls them).  User code is the file; the user's own functions are
named as ``"module:function"``.  ``run(path)`` builds and runs (a list over paths if several).

Sections: [book] file; [liabilities] cash_flows (.npy); [market] seed, paths;
[strategy] name = "fixed_proportions" | "optimised" (+ problem = "module:function"), weights;
[[policies]] name = "prorata_funding" | function = "module:function", other keys as arguments;
[[outputs]] name = "aggregated" (by) | "detail" (year).
Relative file names are read from the configuration file's directory."""
import functools
import importlib
import os
import re
import tomllib

import numpy as np

import lib_e2 as e2

STRATEGIES = dict(fixed_proportions=e2.fixed_proportions, optimised=e2.optimised)
POLICIES = dict(prorata_funding=e2.prorata_funding)
OUTPUTS = dict(aggregated=e2.aggregated, detail=e2.detail)


def function(ref):
    mod, _, name = ref.partition(':')
    return getattr(importlib.import_module(mod), name)


def build(path, name=None):
    with open(path, 'rb') as f:
        cfg = tomllib.load(f)
    here = os.path.dirname(os.path.abspath(path))
    file = lambda p: os.path.join(here, p)  # noqa: E731
    stem = os.path.splitext(os.path.basename(path))[0]
    m = e2.new_model(name or 'M' + re.sub(r'\W', '_', stem))     # a valid modelx name
    e2.add_book(m, file(cfg['book']['file']))
    e2.add_market(m, **cfg.get('market', {}))
    e2.add_liabilities(m, np.load(file(cfg['liabilities']['cash_flows'])))
    st = dict(cfg['strategy'])
    kind = st.pop('name')
    if 'problem' in st:
        st['problem'] = function(st['problem'])
    e2.add_strategy(m, STRATEGIES[kind](**st))
    for p in cfg.get('policies', []):
        p = dict(p)
        f = function(p.pop('function')) if 'function' in p else POLICIES[p.pop('name')]
        e2.add_policy(m, functools.wraps(f)(functools.partial(f, **p)) if p else f)
    for o in cfg.get('outputs', [{'name': 'aggregated'}]):
        o = dict(o)
        e2.add_output(m, OUTPUTS[o.pop('name')](**o))
    return m


def run(path):
    m = build(path)
    n = len(m.Run.scen)
    return m.Run.result() if n == 1 else [m.Run[p].result() for p in range(n)]
