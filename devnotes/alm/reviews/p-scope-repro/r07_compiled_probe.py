"""Probe the compiled scoped model built by r07_compiled_build.py (same command line, cwd = build dir)."""
import gc, os, sys
sys.path.insert(0, os.getcwd())
from scoped_nomx import mx_model as e
from scoped_nomx_cy import mx_model as c
import scoped_nomx_cy._mx_classes as cls_mod

live = {1: (-50.0, 10.0), 2: (-150.0, 20.0), 3: (-250.0, 30.0), 4: (-350.0, 40.0), 5: (-450.0, 50.0)}
P = type(c.Path)
print('hook version', getattr(P, '_mx_collect_hook_version', None),
      'has hook', hasattr(P, '_mx_collect_hook'))
for name, m in (('export', e), ('compiled', c)):
    r = {k: (v.probe, v.lvl) for k, v in m.Path.collect().individual.items()}
    gc.collect()
    path_items = sum(type(o) is type(m.Path) for o in gc.get_objects())
    print(name, 'equal to live:', r == live, r if r != live else '')
    print('   Trial durable cache entries:', len(m.Trial._mx_collect_cache),
          '| Q.level durable entries:', len(getattr(m.Q, '_v_level', {}) or {}),
          '| live Path objects (static + items):', path_items)
