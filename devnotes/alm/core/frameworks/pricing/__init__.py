"""Premium calibration on the core (PREM-1): the premium that makes a pricing target hit a
stated value, the target computed on the core's projection with assets backing the business
(framework-neutral: no regulatory content; the BEL-based price reads FW-1's answer).

* ``model`` -- the pricing model: the core build + ``Path[s].Pricing[p, k]`` (derived from the
  core's ``Run``: the premium p plus the shareholders' capital invested in the opening book's
  mix at node 0, the configuration k's strategy) + Path Cells ``prem_case(p, k)`` (one
  projection, summarised, released) and ``prem_solve(k)`` (``solverlib.root``, or
  ``solverlib.root_affine`` where the target is affine in the premium);
* ``targets`` -- the targets as residuals of the shareholders' cash flows, and the BEL-based
  price.

Why here and not in ``almcore``: the targets name insurance quantities (premium, capital,
hurdle); the core offers the generic calls (a run from an opening amount, ``root``,
``root_affine``) and nothing else is needed.
"""
