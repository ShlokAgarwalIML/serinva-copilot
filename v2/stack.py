"""Step 4: weigh the families, then set the ranges. Everything fitted on H2 2018; checked inside H2 2018 by learning on July to September and testing on October to December."""
import numpy as np, pandas as pd
from scipy.optimize import minimize
from .families import frames
from .score import *
FAM = ["lgbm", "cat", "line", "mlp"]
get = lambda n, k: np.load(DATA / "v2" / f"p-{n}-{k}.npy").astype("f8")

def weights_for(P, y, w):
    """Non-negative weights that sum to one, plus one constant, chosen for the lowest absolute error."""
    n = P.shape[1]
    f = lambda z: np.average(np.sqrt((y - P @ (e := np.exp(z[:n] - z[:n].max())) / e.sum() - z[n]) ** 2 + 1e-3), weights=w)
    best = min((minimize(f, np.r_[4. * np.eye(n)[i] if i < n else np.zeros(n), 0], method="L-BFGS-B", bounds=[(-8, 8)] * n + [(-1, 1)]) for i in range(n + 1)), key=lambda r: r.fun)
    z = best.x
    e = np.exp(z[:n] - z[:n].max()); return e / e.sum(), z[n]

def ranges(kind, d, mid, q10, q90, size):
    lo, hi = np.minimum(q10, mid), np.maximum(q90, mid)
    s = np.maximum(size, .15)
    return {"add": (mid - lo, hi - mid, 1 + 0 * s), "scaled": (mid - lo, hi - mid, s), "sigma": (0 * s, 0 * s, s)}[kind]

def conform(kind, d, *a):
    """Lower and upper sides set separately, a tenth of ads beyond each; negative corrections allowed, sides can never cross the middle."""
    dn, up, s = ranges(kind, d, *a); r, w = d.y.to_numpy() - a[0], cw(d)
    return wq((-r - dn) / s, w, .9), wq((r - up) / s, w, .9)

def apply(kind, c, d, *a):
    dn, up, s = ranges(kind, d, *a)
    return a[0] - np.maximum(dn + c[0] * s, 0), a[0] + np.maximum(up + c[1] * s, 0)

if __name__ == "__main__":
    _, ev = frames(); h, v = ev["h2"], ev["dev"]; q3 = (h.day < T0 + 92).to_numpy(); q4 = (h.cut >= T0 + 92).to_numpy()
    P = {k: np.column_stack([get(n, k) for n in FAM]) for k in ev}
    for n, i in (*((f, [j]) for j, f in enumerate(FAM)), ("mean of four", [0, 1, 2, 3]), ("lgbm+cat", [0, 1]), ("lgbm+cat+line", [0, 1, 2])):
        print(f"{n:16s} Q4 {point(h[q4], P['h2'][q4][:, i].mean(1))['mae']:.4f}  H2 {point(h, P['h2'][:, i].mean(1))['mae']:.4f}  2019 {point(v, P['dev'][:, i].mean(1))['mae']:.4f}")
    a, b = weights_for(P["h2"][q3], h.y.to_numpy()[q3], cw(h[q3])); print("learned on Q3", a.round(2), round(b, 3), "-> Q4", round(point(h[q4], P["h2"][q4] @ a + b)["mae"], 4))
    a, b = weights_for(P["h2"], h.y.to_numpy(), cw(h)); print("learned on H2", a.round(2), round(b, 3), "-> 2019", round(point(v, P["dev"] @ a + b)["mae"], 4), "without constant", round(point(v, P["dev"] @ a)["mae"], 4))
    np.savez(DATA / "v2/stack.npz", a=a, b=b)
    v1 = {k: pd.read_parquet(DATA / f"v2/L0-{k}.parquet") for k in ("h2", "dev")}; f1 = {k: pd.read_parquet(DATA / f"v2/L0f-{k}.parquet") for k in ("h2", "dev")}
    M = {k: P[k] @ a + b for k in ("h2", "dev")}
    print("2019 error cut vs v1", np.round(gain(v, M["dev"], v1["dev"].mid), 4), "vs fair v1", np.round(gain(v, M["dev"], f1["dev"].mid), 4), "vs usual", np.round(gain(v, M["dev"], 0 * v.y), 4))
    A = {k: (M[k], get("q10", k), get("q90", k), get("size", k)) for k in ("h2", "dev")}
    print("v1 range 2019", band(v, v1["dev"].lo, v1["dev"].hi))
    for kind in ("add", "scaled", "sigma"):
        c = conform(kind, h[q3], *(x[q3] for x in A["h2"])); lo, hi = apply(kind, c, h[q4], *(x[q4] for x in A["h2"])); r = band(h[q4], lo, hi)
        c = conform(kind, h, *A["h2"]); print(kind, np.round(c, 3), "Q4", r, "| 2019", band(v, *apply(kind, c, v, *A["dev"])))
