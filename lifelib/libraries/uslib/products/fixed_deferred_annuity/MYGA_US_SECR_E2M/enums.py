"""Category values used by the MYGA_US_SECR_E2M model, held inside the model folder (a model module, read by modelx from this file).

``enums_secr.py``'s four classes, and the two labels that key a table: the surrender charge schedule and the sex,
as ``enums.py`` (MYGA_US_S) spells them. Member values carry no meaning.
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

class Schedule(IntEnum):
    initial = 0
    renewal = 1
    none = 2

class Sex(IntEnum):
    M = 0
    F = 1
