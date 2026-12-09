"""Block Liabilities: cash flows from the .npy file named by ``liab_file``.
References: np, ax, liab_file."""
import numpy
import almx

REFS = dict(np=numpy, ax=almx, liab_file=None)


def liab_cf():
    ax.require(liab_file=liab_file)
    return np.load(liab_file)
