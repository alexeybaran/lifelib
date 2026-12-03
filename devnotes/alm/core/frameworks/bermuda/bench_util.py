"""Small helpers shared by the FW-1 / PREM-1 benches (no modelx)."""
import resource
import sys


def peak_rss_mb():
    """Peak resident set of this process (MB)."""
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / (1024.0 * 1024.0) if sys.platform == 'darwin' else r / 1024.0
