"""Block Outputs: aggregated by column ``by``; instrument detail for ``detail_year`` if given.
References: core, by, detail_year."""
import stubcore

REFS = dict(core=stubcore, by='cls', detail_year=None)


def outputs():
    o = [core.aggregated(by)]
    return o + [core.detail(detail_year)] if detail_year is not None else o
