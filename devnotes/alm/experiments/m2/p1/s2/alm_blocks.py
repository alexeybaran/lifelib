"""N1: Cells formulas of the library's base Spaces (lifelib style: inputs are file names and
parameters held in References; Cells load and build).  Each name is defined by one block only,
so the order of ``bases`` does not matter (checked by ``almx.check_bases``)."""


def book():                                   # Book
    ax.require(book_file=book_file)
    return core.read_book(book_file)


def rates():                                  # Market
    return core.paths(npaths, seed)[path]


def liab_cf():                                # Liabilities
    ax.require(liab_file=liab_file)
    return np.load(liab_file)


def strategy():                               # Strategy
    return core.Optimised(problem) if problem is not None else core.FixedProportions(weights)


def outputs():                                # Outputs
    o = [core.aggregated(by)]
    return o + [core.detail(detail_year)] if detail_year is not None else o


def result():                                 # Run
    return core.run(book(), rates(), liab_cf(), policies(), strategy(), months)[0]


def state(t):
    return core.run(book(), rates(), liab_cf(), policies(), strategy(), months, stop=t)[1]


def month(t):
    return core.month(book(), rates(), liab_cf(), policies(), strategy(), t)


def policies():
    return core.Policies(list(between), outputs(), floor)
