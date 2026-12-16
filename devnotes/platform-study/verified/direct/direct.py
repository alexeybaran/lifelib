"""Pure monthly VA balance transition and a separate fixed cash-flow batch."""
from dataclasses import dataclass
from math import isfinite
import numpy as np


@dataclass(frozen=True)
class Account:
    funds: tuple[float, ...]
    depleted: bool


@dataclass(frozen=True)
class Events:
    premium: float
    allocation: tuple[float, ...]
    withdrawal_due: float
    growth: tuple[float, ...]
    fee_due: float


def total(funds):
    # Preserve the contract's sequential rounded addition even on Python 3.12+.
    value = 0.0
    for balance in funds:
        value += balance
    return value


def deduct(funds, amount, available):
    if available <= 0.0:
        return (0.0,) * len(funds)
    factor = 1.0 - amount / available
    return tuple(value * factor for value in funds)


def collect_fee(funds, due):
    available = total(funds)
    scale = min(1.0, available / due) if due > 0 else 0.0
    return deduct(funds, due * scale, available)


def step(opening: Account, event: Events | None, threshold: float) -> Account:
    """None denotes outside cover. Supply opening at entry, even for delayed issue."""
    if event is None or opening.depleted:
        return Account((0.0,) * len(opening.funds), event is not None)
    bought = tuple(v + w * event.premium
                   for v, w in zip(opening.funds, event.allocation, strict=True))
    available = total(bought)
    held = deduct(bought, min(event.withdrawal_due, available), available)
    grown = tuple(v * g for v, g in zip(held, event.growth, strict=True))
    end = collect_fee(grown, event.fee_due)
    if not all(map(isfinite, end)):
        raise ArithmeticError("nonfinite closing balance")
    return Account(end, total(end) <= threshold)


def prices(cashflows, discounts):
    """Instrument x payment and scenario x payment matrices -> scenario x instrument."""
    cf, df = (np.asarray(x, dtype=np.float64) for x in (cashflows, discounts))
    if cf.ndim != 2 or df.ndim != 2 or cf.shape[1] != df.shape[1]:
        raise ValueError("payment grid mismatch")
    with np.errstate(all="raise"):
        result = df @ cf.T
    if not np.isfinite(result).all():
        raise ArithmeticError("nonfinite price")
    return result
