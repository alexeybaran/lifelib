"""Task E (EBS BEL with portfolio interaction): write the generated inputs of ebs-inputs/.

Usage: python make_ebs_inputs.py [EBS_INPUTS_DIR]     (default: ./ebs-inputs beside this file)

Writes opening_portfolio.csv, zero_curves.csv, scenarios.csv and params.json. No modelx, no randomness:
every value is a stated formula of integers, written with repr() (exact round trip).
The formulas (formulas/*.py), README.md and the expected results (ebs_reference.py) are written apart.
"""
import json
import math
import os
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "ebs-inputs")
T = 495                 # the longest proj_len() of the 14 shipped points
KNOTS = list(range(1, 31))
BOOK_SIZE = 1120        # 80 x the 14 shipped points (EBS-TASK-NOTES.md: sizing)

# ---- base zero curve (annual compounding), knots 1 .. 30 years
def z_base(y):
    return 0.035 + 0.02 * (1.0 - math.exp(-y / 5.0))

# ---- scenarios: shift(t, y) added to the base curve at month t (time tau), knot y years
def ramp(t):            # 0 at t = 0, linear to 1 at t = 120, then 1
    return min(t, 120) / 120.0

def tri(t):             # 0 -> 1 over months 0..60, back to 0 over 60..120, 0 after
    if t <= 60:
        return t / 60.0
    if t <= 120:
        return (120 - t) / 60.0
    return 0.0

def tw(y):              # 0 at 1 year, 1 at 30 years
    return (y - 1) / 29.0

SCENARIOS = [
    ("base", "no change to the base curve", lambda t, y: 0.0),
    ("down", "parallel -1.5% reached linearly over 10 years, then held", lambda t, y: -0.015 * ramp(t)),
    ("up", "parallel +1.5% reached linearly over 10 years, then held", lambda t, y: 0.015 * ramp(t)),
    ("down_up", "parallel -1.5% reached over 5 years, back to base over the next 5", lambda t, y: -0.015 * tri(t)),
    ("up_down", "parallel +1.5% reached over 5 years, back to base over the next 5", lambda t, y: 0.015 * tri(t)),
    ("down_steepen", "-1.5% at 1 year to -1.0% at 30 years (linear in term), reached over 10 years",
     lambda t, y: ramp(t) * (-0.015 + 0.005 * tw(y))),
    ("down_flatten", "-1.0% at 1 year to -1.5% at 30 years, reached over 10 years",
     lambda t, y: ramp(t) * (-0.010 - 0.005 * tw(y))),
    ("up_steepen", "+1.0% at 1 year to +1.5% at 30 years, reached over 10 years",
     lambda t, y: ramp(t) * (0.010 + 0.005 * tw(y))),
    ("up_flatten", "+1.5% at 1 year to +1.0% at 30 years, reached over 10 years",
     lambda t, y: ramp(t) * (0.015 - 0.005 * tw(y))),
]
LIAB_TENOR = 7          # the liability's market rate and MVA reference yield move with the 7-year rate

# ---- opening portfolio: 40 fixed-rate bonds, semiannual coupons
def opening_bonds():
    rows = []
    for k in range(40):
        maturity = 9 * (k + 1)                                  # 9 .. 360 months
        coupon = round(0.0325 + 0.035 * ((7 * k) % 40) / 39.0, 6)   # 3.25% .. 6.75%, scattered over maturities
        weight = 1.0 + 0.125 * ((3 * k) % 5)                    # 1.0 .. 1.5
        rows.append((f"B{k + 1:02d}", coupon, maturity, weight))
    return rows


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "opening_portfolio.csv"), "w") as f:
        f.write("bond_id,coupon_rate,maturity_month,face_weight\n")
        for b, c, m, w in opening_bonds():
            f.write(f"{b},{c!r},{m},{w!r}\n")
    with open(os.path.join(OUT, "zero_curves.csv"), "w") as f:
        f.write("scenario,tau,liab_rate_shift," + ",".join(f"z{y}" for y in KNOTS) + "\n")
        for name, _, sh in SCENARIOS:
            for tau in range(T + 1):
                zs = [z_base(y) + sh(tau, y) for y in KNOTS]
                f.write(f"{name},{tau},{sh(tau, LIAB_TENOR)!r}," + ",".join(repr(z) for z in zs) + "\n")
    with open(os.path.join(OUT, "scenarios.csv"), "w") as f:
        f.write("scen_id,scenario,description\n")
        for i, (name, desc, _) in enumerate(SCENARIOS):
            f.write(f'{i},{name},"{desc}"\n')
    params = {
        "task": "E: EBS BEL with portfolio interaction (PILOT-EBS-TASK.md)",
        "book_size": BOOK_SIZE,
        "n_points": 14,
        "book_rule": "policy n (0 .. book_size-1) is shipped model point n mod 14",
        "T": T,
        "scenarios": [s[0] for s in SCENARIOS],
        "curve": {"knots_years": KNOTS, "compounding": "annual", "interpolation": "linear in years between knots, flat outside 1..30",
                  "base": "z(y) = 0.035 + 0.02 * (1 - exp(-y / 5))", "liab_rate_shift_tenor_years": LIAB_TENOR,
                  "max_term_months": 360},
        "portfolio": {"n_open": 40, "buffer_ratio": 0.01, "reinv_term_years": [5, 10, 20],
                      "reinv_weight": [0.25, 0.5, 0.25], "coupon_frequency_months": 6},
        "liability": {"crediting_spread": 0.0055},
        "solve": {
            "unknown": "opening amount A",
            "A0": "sum over the book's policies of av_pp_init() * pols_if_init()",
            "A1": "1.1 * A0",
            "update": "A[k+1] = A[k] - V[k] * (A[k] - A[k-1]) / (V[k] - V[k-1])  (secant, left to right as written)",
            "V": "Portfolio.terminal_value() of the trial with opening amount A[k]",
            "stop": "after the trial k with abs(V[k]) <= tol * abs(A[k]); BEL = A[k]; trials = k + 1",
            "tol": 1e-7,
            "max_trials": 12,
        },
    }
    json.dump(params, open(os.path.join(OUT, "params.json"), "w"), indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
