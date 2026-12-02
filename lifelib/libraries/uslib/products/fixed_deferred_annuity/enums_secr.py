"""Category values used by the MYGA_US_SECR_E saved model (the labels its formulas pass or compare).

The four classes of ``enums.py`` (MYGA_US_S) that the in-force text needs, with ``PolTiming`` gaining ``BEF_NB``,
the count in force before the month's new business, a timing MYGA_US_SEC adds. Member values carry no meaning.
"""

from enum import IntEnum


class AvTiming(IntEnum):
    BEF_WD = 0
    BEF_INV = 1
    EOM = 2

class PolTiming(IntEnum):
    BEF_DECR = 0
    BEF_MORT = 1
    BEF_LAPSE = 2
    AFT_DECR = 3
    BEF_NB = 4

class Kind(IntEnum):
    DEATH = 0
    LAPSE = 1
    ANNUITIZATION = 2
    MATURITY = 3
    ALL = 4

class RateColumn(IntEnum):
    mva_ref_yield = 0
    market_rate = 1
