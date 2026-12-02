"""Adapter from a ScenarioSet to lifelib-assets BondPortfolio's curve inputs (oracle runs).

BondPortfolio values each (scen_id, t) on one curve: a QuantLib ZeroCurve (``curve_nodes.csv``,
linear in the zero rate, day counter / compounding of ``curve_params.csv``) with optional
scalar spreads per ``spread_id`` (``spreads.csv``) applied as a ZeroSpreadedTermStructure.

Mapping (exact where stated):

* valuation date of time node ``m`` = ``base_date + m months`` (QuantLib ``Date + Period``:
  the day is clipped to the month's length);
* one disc role -> one ZeroCurve: Actual365Fixed, Continuous, extrapolate = 1 (flat forward,
  as the context), nodes written by **date** ``val_date + round(365 tau)``.  Exact when every
  ``365 * grid`` is a whole number of days (``day_grid``); otherwise each node is written at
  the nearest day with the context's zero rate there, and interpolation between nodes differs
  (``exact`` is False in the result);
* spread roles over that disc role -> ``spreads.csv`` rows (``spread_id`` = bucket); exact
  only for a spread flat in tenor (BondPortfolio's spreads are scalars).  Their compounding
  goes to ``spread_compounding`` / ``spread_frequency`` (one per (scen_id, t)).
"""
from __future__ import annotations

import calendar
import csv
import datetime
from pathlib import Path

import numpy as np

from .schema import SIMPLE, COMPOUNDED, CONTINUOUS

_EPOCH = datetime.date(1899, 12, 30)
_COMP = {SIMPLE: 'Simple', COMPOUNDED: 'Compounded', CONTINUOUS: 'Continuous'}
_FREQ = {-1: 'NoFrequency', 0: 'Once', 1: 'Annual', 2: 'Semiannual', 4: 'Quarterly',
         12: 'Monthly'}


def serial_to_date(serial):
    return _EPOCH + datetime.timedelta(days=int(serial))


def date_to_serial(d):
    return (d - _EPOCH).days


def add_months(serial, m):
    d = serial_to_date(serial)
    y, mo = divmod(d.month - 1 + int(m), 12)
    y += d.year
    day = min(d.day, calendar.monthrange(y, mo + 1)[1])
    return date_to_serial(datetime.date(y, mo + 1, day))


def day_grid(days):
    """A tenor grid in years whose nodes are whole days (Act/365F): exact for oracles."""
    return np.asarray(days, dtype=float) / 365.0


def write_curve_inputs(sset, folder, *, disc_role, scenarios, months):
    """Write valuation_dates.csv, curve_params.csv, curve_nodes.csv and spreads.csv for the
    given scenarios (BondPortfolio scen_id = position + 1) and time nodes (t = position)."""
    from marketlib import SetInfo, make_context
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    info = SetInfo(sset)
    c = sset.role_index(disc_role)
    spreads = [(j, r) for j, r in enumerate(sset.roles)
               if r.kind == 'spread' and r.base == disc_role]
    days = 365.0 * sset.grid
    exact = bool(np.all(np.abs(days - np.round(days)) < 1e-9))
    flat = True
    scomp = {(r.spread_comp, r.spread_freq) for _, r in spreads}
    if len(scomp) > 1:
        raise ValueError('BondPortfolio takes one spread compounding per (scen_id, t)')
    scomp = scomp.pop() if scomp else (CONTINUOUS, -1)
    vd = [add_months(sset.base_date, m) for m in months]
    with open(folder / 'valuation_dates.csv', 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['t', 'val_date'])
        for t, d in enumerate(vd):
            w.writerow([t, serial_to_date(d).isoformat()])
    with open(folder / 'curve_params.csv', 'w', newline='') as fp, \
            open(folder / 'curve_nodes.csv', 'w', newline='') as fn, \
            open(folder / 'spreads.csv', 'w', newline='') as fs:
        wp, wn, ws = csv.writer(fp), csv.writer(fn), csv.writer(fs)
        wp.writerow(['scen_id', 't', 'curve_type', 'day_counter', 'compounding', 'frequency',
                     'extrapolate', 'flat_rate', 'spread_compounding', 'spread_frequency'])
        wn.writerow(['scen_id', 't', 'node', 'date', 'tenor', 'rate'])
        ws.writerow(['scen_id', 't', 'spread_id', 'spread'])
        for si, s in enumerate(scenarios):
            path = sset.path(s)
            for t, m in enumerate(months):
                ctx = make_context(info, path, int(m))
                wp.writerow([si + 1, t, 'ZeroCurve', 'Actual365Fixed', 'Continuous', 'Annual', 1,
                             '', _COMP[scomp[0]], _FREQ[scomp[1]]])
                last = -1
                for g, d in enumerate(np.round(days).astype(int)):
                    if d <= last:
                        continue
                    last = d
                    rate = ctx.zero[c, g] if exact else ctx.zero_rate(c, d / 365.0)
                    wn.writerow([si + 1, t, g, serial_to_date(vd[t] + d).isoformat(), '',
                                 repr(float(rate))])
                for j, r in spreads:
                    row = np.asarray(ctx.zero[j])
                    flat = flat and bool(np.all(row == row[0]))
                    ws.writerow([si + 1, t, r.bucket, repr(float(row[0]))])
    return {'exact_curve': exact, 'flat_spreads': flat, 'val_dates': vd}
