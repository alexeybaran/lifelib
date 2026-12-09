"""Block Book: the instrument table from a CSV file named by the Reference ``book_file``.
References (pass ``refs=REFS`` to import_module): core, ax, book_file."""
import almx
import stubcore

REFS = dict(core=stubcore, ax=almx, book_file=None)


def book():
    ax.require(book_file=book_file)
    return core.read_book(book_file)
