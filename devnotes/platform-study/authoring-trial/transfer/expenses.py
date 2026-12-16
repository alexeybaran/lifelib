import sys


def fee_by_amount(x: float) -> float:
    return 0.1875 * x


def expenses(active, acq, count, maint, inflation, lives):
    if not active:
        return 0.
    return acq * count + maint / 12 * inflation * lives + fee_by_amount(lives)


for line in sys.stdin:
    print(expenses(*map(float, line.split())), flush=True)
