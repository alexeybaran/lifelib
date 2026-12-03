"""Bermuda EBS scenario-based approach, layer 1 (FW-1): the BEL as the largest least opening
asset amount over the nine prescribed paths, by a funding solve on the core's projection.

* ``assumptions`` -- the framework's data and choices, each with its source (D&D costs,
  sales, reinvestment, eligibility, discount role, control variable, terminal condition);
* ``solve`` -- the funding solve of one path on a trial callable (bracket, narrowing by the
  residual, ``solverlib.least_feasible``, monotonicity check, statuses);
* ``model`` -- the framework model: the core build + the nine paths + ``Path[s].Trial[b, k]``
  (derived from the core's ``Run``) + Path Cells ``sba_trial``, ``sba_solve`` + collect;
* ``run`` -- drivers (serial / free-threaded workers / processes) and the BEL table.

The nine paths themselves are ``frameworks.bermuda_sba`` (moved out of the core in X-INT).
"""
