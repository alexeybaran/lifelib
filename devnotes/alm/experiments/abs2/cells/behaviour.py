"""Behaviour: the inputs of the behavioural model and the choice of model (References), and
the rate inputs they produce for the loan projection.

Inputs (References): the standard model's coefficients (turnover ... cdr_cap ... sev_max, as
in params.PREPAY / DEFAULT / SEVERITY), the recovery ``lag``, and the choices
  prepay_model   0 standard library formula; 1 user CPR by age (Cells user_cpr); 2 user rates per
                 loan and month from Cells (Loan[i, 1].smm: the Cells, not the library)
  default_model  0 standard; 1 user CDR by age (Cells user_cdr); 2 user rates per loan from Cells
  method         how the standard formulas reach the engine: 0 fused (inside the loan loop),
                 1 rate tables per loan, 2 the same filled per chunk, 3 behavioural buckets
  reference      1: project with the scalar per-loan reference Cells instead of the library
  chunk, threads the library's chunk size and threads
"""


def prepay_coef():
    return np.array([turnover, ramp, refi_max, refi_mid, refi_slope, burn, cpr_cap])


def default_coef():
    return np.array([cdr_base, fico_ref, fico_scale, ltv_ref, age_peak, age_decline, age_span,
                     age_floor, io_shock, io_shock_m, cdr_cap])


def severity_coef():
    return np.array([sev_a, sev_b, sev_pivot, sev_min, sev_max])


def cp(k):
    """Prepayment coefficient k (TURNOVER, RAMP, ...: the order of prepay_coef)."""
    return float(prepay_coef()[k])


def cd(k):
    return float(default_coef()[k])


def cs(k):
    return float(severity_coef()[k])


def user_cpr(a):
    """A user's CPR by loan age a (months): a ramp to a plateau, then a slow decline."""
    if a < user_ramp:
        return user_peak * a / user_ramp
    x = user_peak - user_decay * (a - user_ramp)
    return x if x > user_floor else user_floor


def user_cdr(a):
    """A user's CDR by loan age a."""
    if a < user_cdr_ramp:
        return user_cdr_peak * a / user_cdr_ramp
    return user_cdr_peak


def by_age(cpr_or_cdr):
    """[1, 1, nage] monthly rates by age from a CPR/CDR curve by age: one table row shared by
    every loan, read at column age0 + w (the engine's offset)."""
    out = np.zeros((1, 1, nage))
    for a in range(nage):
        r = user_cpr(a) if cpr_or_cdr == 0 else user_cdr(a)
        out[0, 0, a] = -math.expm1(math.log1p(-r) / 12.0)
    return out


def standard():
    """1 when both rates are the standard library formulas (the fused path is allowed)."""
    return 1 if prepay_model == 0 and default_model == 0 else 0
