import sys, gc
sys.argv = ['x', 'A', '5000']
import batch_w14 as B
X = B.Ctx('A', 5000, 1, False)
inputs, books, steps = B.plan('A', 5000)
X.attach(inputs, books)
X.w14path.load_sec(X.w14path.LIAB14, X.w14path.BOOKS[14])
print('start', B.rss() >> 20)
X.book(0, 0)
print('book', B.rss() >> 20)
for i in (1, 3):
    rec = {}
    P = X.path_item(i, rec)
    tb = P.tb
    print(i, 'made', B.rss() >> 20, rec['path_mem'], tb.table_bytes() >> 20)
    del P
    X.release_path(i)
    gc.collect()
    refs = [type(r).__name__ for r in gc.get_referrers(tb)]
    print(i, 'released', B.rss() >> 20, 'tb refcount', sys.getrefcount(tb), refs[:8])
    del tb
    gc.collect()
    print(i, 'after del tb', B.rss() >> 20)
import almcore.marketlib as mkl
from almcore.marketlib.context import MarketContext
gc.collect()
n = sum(1 for o in gc.get_objects() if type(o).__name__ == 'MarketContext')
print('contexts alive (gc-tracked)', n)
P0 = X.inputs[0]
print('path0 obj', 'path_obj' in P0, len(getattr(X.m.Book[0].shared.path, '_ctx', {})))
import ctypes
ctypes.CDLL('libc.so.6').malloc_trim(0)
print('after malloc_trim', B.rss() >> 20)
