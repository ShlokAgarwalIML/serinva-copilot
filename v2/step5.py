import json, warnings
from itertools import product
from multiprocessing import get_context
import numpy as np, pandas as pd
from .campaigns import *
from .families import frames
from .stack import FAM, get, weights_for, conform, apply
warnings.filterwarnings("ignore")

def forecasts():
    _, ev = frames(); h = ev["h2"]; P = {k: np.column_stack([get(n, k) for n in FAM]) for k in ev}
    a, b = weights_for(P["h2"], h.y.to_numpy(), cw(h)); print("stack weights", dict(zip(FAM, a.round(2))), "constant", round(b, 3))
    M = {k: P[k] @ a + b for k in ev}; A = {k: (M[k], get("q10", k), get("q90", k), get("size", k)) for k in ev}; c = conform("sigma", h, *A["h2"])
    out = {}
    for k in ev:
        lo, hi = apply("sigma", c, ev[k], *A[k]); out[k] = pd.DataFrame(dict(mid=M[k], lo=lo, hi=hi, sigma=(hi - lo) / 2.563))
    return ev, out

if __name__ == "__main__":
    ev, F = forecasts(); [v.to_parquet(DATA / f"v2/L4-{k}.parquet") for k, v in F.items()]
    base = misses(ev["h2"], F["h2"].mid.to_numpy(), F["h2"].sigma.to_numpy())
    T = pools(ev["plans_tune"], F["plans_tune"]); print("2018 campaigns", len(T) * 4)
    tau2 = float(np.var(F["h2"].mid)); base |= dict(tau2=tau2, tilt=0.0, floor_q=.1, smear=.5, sims=500)
    with get_context("fork").Pool(4) as pool:
        for pull, sm in product((0, .1, .3, 1), (0, .25, .5)):
            s = summary(run(pool, T, "v2", base | dict(pull=pull, smear=sm))); print(f"pull {pull} smear {sm}: views {s['all']['got']:,.0f} bias {s['all']['bias']:+.3f} by rule {[round(s[r]['bias'],3) for r in RULES]} floor {s['all']['floor']:.3f}", flush=True)
