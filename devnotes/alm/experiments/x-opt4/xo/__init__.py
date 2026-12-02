"""Synthetic market, unit economics, liabilities and instances -- copied unchanged from
../x-opt/xo (only the imports of the state dataclasses now point at almopt.state).  The
compiled kernel that replaces ``ue.evaluate`` at decisions is almopt.kernel; ``ue`` stays the
reference implementation and the cohort format (flows) the portfolio reads."""
