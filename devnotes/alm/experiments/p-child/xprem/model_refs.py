"""set_refs for live, exported and compiled TermPricing alike (no modelx import)."""

SPACES = ('Base', 'PricingR', 'PricingS', 'PricingV', 'PricingK', 'Calib', 'CalibK', 'CalibC',
          'Book', 'CalibN', 'CalibR')


def set_refs(model, **refs):
    """Set References on every Space that has them.  An export copies inherited References
    into each Space, so a derived Space does not follow its base there; set them on a model
    instance before anything is computed (no invalidation in an export)."""
    spaces = [getattr(model, n) for n in SPACES] + [
        model.Calib.Trial, model.CalibN.Trial, model.CalibR.Trial]
    for sp in spaces:
        for k, v in refs.items():
            if hasattr(sp, k):
                setattr(sp, k, v)


def set_points(model, points):
    for n in ('PricingS', 'PricingV', 'Calib', 'CalibK', 'CalibC', 'CalibN', 'CalibR'):
        setattr(getattr(model, n), 'points', tuple(points))
