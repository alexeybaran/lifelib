"""Bind confirmed first-hit dates using the host's economic rules."""

import importlib
import json
from pathlib import Path

import numpy as np

PRODUCTS = json.loads(Path(__file__).with_name('reports.json').read_text(encoding='utf-8'))


def bound_fund_dates(product, package, model):
    projection = model.Projection
    data = model.Data
    scan = importlib.import_module(package + '._mx_prepared_scan')
    duration = np.asarray(data.duration_mth())
    horizon = 12 * (int(projection.omega_age) - np.asarray(data.age_at_entry()))
    start = np.maximum(0, -duration)
    if product == 'ULB_UK_SEC':
        search = scan.PreparedLoop(projection, horizon + 1)
        hit = search.first_at_or_below(start, projection.depletion_threshold)
        return np.where((hit >= 0) & (hit + duration < horizon), hit + duration, horizon + 1)
    if product != 'WP_UK_SEC':
        raise ValueError(f'No economic rule for {product}')
    unitised = np.asarray(data.chassis_code()) == projection.UWP_BOND
    horizon = np.where(unitised, horizon, 12 * np.asarray(data.policy_term()))
    start = np.where(unitised & (np.asarray(data.wd_rate()) > 0), start, horizon - duration)
    search = scan.PreparedLoop(projection, horizon + 1)
    hit = search.first_at_or_below(start, 1e-9)
    return np.where((hit >= 0) & (hit < 1357), hit + duration, horizon + 1)


def loop_report(name, package, model, verify=False):
    native = importlib.import_module(package + '._mx_prepared_loop')
    if 'scan' in PRODUCTS[name]:
        dates = bound_fund_dates(name, package, model)
        if verify:
            cell = PRODUCTS[name]['planner']['bound_override']
            expected = [getattr(model.Projection[i], cell)() for i in range(len(dates))]
            np.testing.assert_array_equal(dates, expected)
        return native.PreparedLoop(model.Projection, dates)
    return native.PreparedLoop(model.Projection)
