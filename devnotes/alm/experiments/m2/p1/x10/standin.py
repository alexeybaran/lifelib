"""A STAND-IN for the expensive inner run of a Bermuda-type solve (the real model is not in
this container).  It has the shape the search depends on, not the model's numbers:

* input b: the scale of the opening assets (about 1.0);
* output: ``min_cash`` (the least liquidity over a 50-year run), increasing in b, piecewise
  smooth with kinks: the minimum over 600 monthly terms, each increasing in b with a kink where
  a funding sale starts (steeper below: sales at a haircut) and a smooth part;
* options: a jump (a sale of a minimum ticket switches on: a step in min_cash), deterministic
  noise (an inner optimiser in fast mode: plans equal to a cold solve only to ~1e-8, so
  min_cash carries an x-dependent error of that relative size), a flat stretch near the root
  (badly conditioned);
* each call counts as one trial of 5 s (``calls`` x 5 s), and sleeps not at all.

Paths: ``seed`` gives a different path (9 paths: seeds 0..8).
"""
import hashlib
import math

import numpy as np

TRIAL_SECONDS = 5.0


class InnerRun:
    def __init__(self, seed=0, months=600, jump=0.0, noise=0.0, flat=False):
        rng = np.random.default_rng(1000 + seed)
        self.r = 0.85 + 0.25 * rng.random(months)            # where month t's term crosses 0
        self.s = 1.0 + 4.0 * rng.random(months)              # slope above the sale kink
        self.h = 3.0 * rng.random(months)                    # extra slope below it (haircut)
        self.p = self.r + 0.02 * rng.standard_normal(months)  # where sales start
        self.u = 0.3 * rng.random(months)                    # smooth part
        self.jump, self.noise, self.flat = jump, noise, flat
        self.calls = 0
        self.seed = seed
        self._jump_at = None

    def __call__(self, b):
        self.calls += 1
        return self.min_cash(b)

    def min_cash(self, b):
        b = float(b)
        terms = (self.s * (b - self.r) - self.h * np.maximum(0.0, self.p - b)
                 + self.u * (math.sqrt(max(b, 1e-12)) - np.sqrt(self.r)))
        g = float(terms.min())
        if self.flat:
            # a stretch where the margin hardly moves with b (slope 1e-3 of normal)
            g = g if abs(g) > 0.02 else 1e-3 * g + (0.0 if g == 0 else 0.0)
        if self.jump:
            if self._jump_at is None:
                self._jump_at = self.root_exact(no_jump=True) - 3e-4
            if b >= self._jump_at:
                g += self.jump
        if self.noise:
            hsh = hashlib.blake2b(np.float64(b).tobytes(), digest_size=8).digest()
            e = (int.from_bytes(hsh, 'little') / 2 ** 64 - 0.5) * 2
            g += self.noise * e * max(1.0, abs(b))
        return g

    def root_exact(self, no_jump=False, tol=1e-15):
        """The true least feasible b, by bisection on the cheap closed form (not a trial)."""
        saved_j, saved_n = self.jump, self.noise
        if no_jump:
            self.jump = 0.0
        self.noise = 0.0
        lo, hi = 0.1, 5.0
        while hi - lo > tol * hi:
            mid = 0.5 * (lo + hi)
            if self.min_cash(mid) >= 0:
                hi = mid
            else:
                lo = mid
            if hi - lo < 1e-16:
                break
        self.jump, self.noise = saved_j, saved_n
        return hi


class CreditedRate:
    """STAND-IN for a fixed point between liabilities that react to assets and the asset run:
    x = credited rates for n buckets; T(x) = asset yields earned when the liabilities credit x
    (more credited -> more assets sold -> lower yield; kinks where a bucket's sales start)."""

    def __init__(self, n=5, seed=0, contraction=0.7):
        rng = np.random.default_rng(seed)
        self.y0 = 0.03 + 0.01 * rng.random(n)
        A = rng.standard_normal((n, n))
        A = A / np.abs(np.linalg.eigvals(A)).max() * contraction
        self.A = A
        self.k = 0.02 + 0.01 * rng.random(n)
        self.calls = 0

    def __call__(self, x):
        self.calls += 1
        x = np.atleast_1d(np.asarray(x, float))
        z = self.A @ (x - 0.03)
        # Lipschitz constant up to |contraction| (+0.05 from the bucket kink): the slope is 1
        # where z > 0 and 0.6 where z < 0
        return self.y0 - np.maximum(z, 0) - 0.6 * np.minimum(z, 0) \
            - 0.05 * np.maximum(0.0, x - self.y0 - self.k)
