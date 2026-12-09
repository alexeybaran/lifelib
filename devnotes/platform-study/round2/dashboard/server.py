"""Round 2 dashboard slice: a browser page with one control (the opening funding ratio of the Milestone II asset
step, 5,000 instruments x 600 months) and an engine that recomputes the run on every change.

  --engine julia      the Julia port (asset/w6step.jl) called in-process through juliacall; one engine thread owns
                      Julia and serves a queue, so HTTP worker threads never call Julia themselves
  --engine incumbent  the project's compiled modelx model, form K (modelx-cython + Cython kernel), in-process:
                      Run[b] is a new item per amount (a compiled model has no invalidation), released after reading

GET /            the page (page.html);  GET /run?ratio=R  -> JSON {value: [600], final, funding_months, engine_ms, engine}
Usage: python server.py --engine julia|incumbent [--port 8765] [--n 5000]
"""
import argparse, json, os, queue, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ap = argparse.ArgumentParser(); ap.add_argument("--engine", required=True); ap.add_argument("--port", type=int, default=8765); ap.add_argument("--n", type=int, default=5000)
args = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__)); T0 = time.perf_counter()
jobs = queue.Queue()


def julia_engine():
    from juliacall import Main as jl
    import numpy as np
    jl.include(os.path.join(HERE, "..", "asset", "w6step.jl"))
    jl.seval(f'const L = load_w6("/root/alm_build/platform-review2/asset/w6_{args.n}")')
    jl.seval("""function dash(ratio::Float64)
        out = zeros(nq(L), L.T); run_w6!(out, L, ratio * L.liab0)
        return out[11, :], count(==(2.0), view(out, 1, :))
    end""")
    jl.dash(1.05)
    def run(ratio):
        v, nf = jl.dash(float(ratio)); v = np.asarray(v)
        return v.tolist(), int(nf)
    return run


def incumbent_engine():
    sys.path.insert(0, "/home/user/lifelib/devnotes/alm/experiments/m2/w6")
    import nenv  # noqa: F401
    import ref, w6alm, check
    path, spec, S, mis, info = ref.setup(args.n)
    refs, tb = w6alm.path_arrays(path, spec, S)
    m, refs, tb = check.load("K", "cy", args.n, refs, tb)
    w6alm.fill(tb, 1)
    liab0 = float(refs["liab0"]); m.Run[1.05 * liab0].value(599)
    def run(ratio):
        b = float(ratio) * liab0
        s = m.Run[b]; s.value(599)
        v = [s.value(t) for t in range(600)]
        nf = -1                       # the compiled model's months are read by Cell; the funding count is not one of its Cells
        del m.Run[b]
        return v, nf
    return run


def engine_thread():
    run = julia_engine() if args.engine == "julia" else incumbent_engine()
    print(f"engine {args.engine} ready {time.perf_counter() - T0:.2f} s after start", flush=True)
    ready.set()
    while True:
        ratio, box = jobs.get()
        t0 = time.perf_counter()
        try: v, nf = run(ratio); box.append(dict(value=v, final=v[-1], funding_months=nf, engine_ms=(time.perf_counter() - t0) * 1e3, engine=args.engine))
        except Exception as e: box.append(dict(error=repr(e)))
        box.done.set()


class Box(list):
    def __init__(self): super().__init__(); self.done = threading.Event()


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/run":
            box = Box(); jobs.put((float(parse_qs(u.query).get("ratio", ["1.05"])[0]), box)); box.done.wait()
            body = json.dumps(box[0]).encode(); ctype = "application/json"
        elif u.path == "/report":                 # the page's own measurement of 40 moves of the control (page.html?autotest)
            print("PAGE", parse_qs(u.query).get("r", [""])[0], flush=True); body = b"{}"; ctype = "application/json"
        else:
            body = open(os.path.join(HERE, "page.html"), "rb").read(); ctype = "text/html; charset=utf-8"
        self.send_response(200); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)


ready = threading.Event()
threading.Thread(target=engine_thread, daemon=True).start()
ready.wait()
ThreadingHTTPServer(("127.0.0.1", args.port), H).serve_forever()
