"""Market rows by view: mortgage rate, one-month index and ln P(v, w), months 0..360."""


def table(s):
    """[vpp, 3, 361] for path s (built once per path from the market module)."""
    return market.view_table(s)


def mr(view, w):
    return float(table(view // vpp)[view % vpp, 0, w])


def idx(view, w):
    return float(table(view // vpp)[view % vpp, 1, w])


def ldf(view, w):
    return float(table(view // vpp)[view % vpp, 2, w])
