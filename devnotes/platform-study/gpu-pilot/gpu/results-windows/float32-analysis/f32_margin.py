"""ULSG shadow account (sg_pp) and VA account-value run-off under float32: where the error arises, how it compares
with each policy's own scale, and how close the guarantee test comes to flipping."""
import os, sys
import numpy as np

PILOT = r"C:\claude\lifelib\devnotes\platform-study\gpu-pilot"
sys.path.insert(0, os.path.join(PILOT, "gpu"))
sys.path.insert(0, PILOT)
from gpu_build import generate
from gpu_routes import open_device, GpuModel, Inputs
from pilot.models import spec

dev = open_device("cupy")


def perpol(model, prec):
    sp = spec(model)
    inp = Inputs(sp.input_dir)
    d, meta = generate(sp.name, prec, os.path.join(PILOT, "gpu", "build-run", "gpu"))
    gm = GpuModel(dev, open(os.path.join(d, "kernel.cu")).read(), meta)
    gm.upload(inp, inp.P, True)
    _t, err, pp, _x = gm.run(inp.T, 4096, perpol=True)
    return inp, np.array(pp)


# ---------------- ULSG
inp, f = perpol("ulsg", "float")
_, g64 = perpol("ulsg", "double")
ref = inp.ref_shipped
Q = inp.Q
sg, act, st = Q.index("sg_pp"), Q.index("is_guar_active"), Q.index("status")
print("ULSG: GPU float64 per-policy max |diff| sg_pp:", float(np.abs(g64[:, sg] - ref[:, sg]).max()))
for p in range(inp.P):
    R, F = ref[p, sg], f[p, sg]
    live = R != 0
    if not live.any():
        continue
    scale = np.abs(R).max()
    e = np.abs(F - R)
    # margin of the in-force test: |SG| against the float32 error at the same month (loans are not output; SG is
    # the test's main term). Smallest |SG| over months where SG is not exactly zero.
    nz = np.nonzero(live)[0]
    i = nz[np.argmin(np.abs(R[nz]))]
    sign_flips = int(np.sum(np.sign(F[live]) != np.sign(R[live])))
    ratio = np.abs(R[nz]) / np.maximum(e[nz], 1e-300)
    j = nz[np.argmin(ratio)]
    print(f"  policy {p}: months {nz[0]}-{nz[-1]}, scale {scale:,.0f}, max err {e.max():,.2f} at m{int(np.argmax(e))} "
          f"({e.max() / scale:.1e} of scale), min|SG| {abs(R[i]):,.2f} at m{i} (err there {e[i]:.3f}), "
          f"min |SG|/err {ratio.min():.1f} at m{j} (SG {R[j]:,.2f}, f32 {F[j]:,.2f}), sign flips {sign_flips}, "
          f"is_guar_active equal {bool(np.array_equal(F[ :, ] if False else f[p, act], ref[p, act]))}, "
          f"status equal {bool(np.array_equal(f[p, st], ref[p, st]))}")
    # error growth: error at every 120 months
    print("     err every 120 m:", [f"{e[t]:.2f}" for t in range(0, inp.T, 120)],
          " SG:", [f"{R[t]:,.0f}" for t in range(0, inp.T, 120)])

# ---------------- VA: account value run-off
inp, f = perpol("va", "float")
ref = inp.ref_shipped
Q = inp.Q
av = Q.index("av_pp")
print("VA av_pp:")
for p in range(inp.P):
    R, F = ref[p, av], f[p, av]
    if not (R != 0).any():
        continue
    scale = np.abs(R).max()
    e = np.abs(F - R)
    sig = np.abs(R) >= 1e-3 * scale
    rel = np.where(sig, e / np.where(R == 0, 1, np.abs(R)), 0)
    k = int(np.argmax(rel))
    zr = np.nonzero(R == 0)[0]; zf = np.nonzero(F == 0)[0]
    first0r = int(zr[zr > np.nonzero(R)[0][0]][0]) if (zr > np.nonzero(R)[0][0]).any() else -1
    first0f = int(zf[zf > np.nonzero(F)[0][0]][0]) if (zf > np.nonzero(F)[0][0]).any() else -1
    print(f"  policy {p}: scale {scale:,.0f}, max err {e.max():,.3f} ({e.max() / scale:.1e} of scale), "
          f"max rel {rel.max():.1e} at m{k} (ref {R[k]:,.2f}, f32 {F[k]:,.2f}), AV first reaches 0: ref m{first0r} f32 m{first0f}")
