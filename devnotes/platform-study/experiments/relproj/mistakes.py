"""Five typical modelling mistakes, each made on purpose in the liability toy.
What matters: is the mistake reported before any number is produced, and how clearly?
Usage: python mistakes.py
"""
import importlib
import sys

import relproj
from relproj import maximum, sum_over, where


def fresh():
    sys.modules.pop("liab_model", None)
    return importlib.import_module("liab_model")


def attempt(title, change):
    lm = fresh()
    try:
        change(lm)
        lm.M.compile(outputs=["total_cf", "pv_cf"])
        print(f"{title}\n    NOT CAUGHT at model build\n")
    except Exception as e:  # noqa: BLE001
        print(f"{title}\n    caught at model build: {type(e).__name__}: {e}\n")


def circular(lm):
    @lm.M.per_instrument
    def interest(t):                       # uses the closing account value of the same month
        return lm.av_pp(t) * lm.cred_rate(t) / 12.0
    lm.interest = interest


def python_if(lm):
    @lm.M.per_instrument
    def sc_rate(t):                        # a Python 'if' on a model value
        if lm.sc_months(t) > 0:
            return 0.07
        return 0.0


def wrong_lag(lm):
    @lm.M.per_instrument
    def deaths(t):                         # reaches two months back
        return lm.pols_if(t - 2) * lm.mort_rate(t)


def misspelt(lm):
    @lm.M.per_instrument
    def lapses(t):                         # a name that does not exist
        return (lm.pols_if(t - 1) - lm.death(t)) * lm.lapse_rate(t)


def no_opening(lm):
    @lm.M.per_instrument
    def av_pp(t):                          # the opening value was forgotten
        return lm.av_pp(t - 1) + lm.interest(t)
    lm.av_pp = av_pp


for title, change in [("1. circular definition inside a month", circular),
                      ("2. Python 'if' on a model value", python_if),
                      ("3. lag outside the declared window", wrong_lag),
                      ("4. misspelt variable name", misspelt),
                      ("5. missing opening value", no_opening)]:
    attempt(title, change)
