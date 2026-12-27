import warnings
from multiprocessing import get_context
import numpy as np, pandas as pd
from .campaigns import *
from .families import frames
warnings.filterwarnings("ignore")
def v1cols(p): return pd.DataFrame(dict(mid=p.mid.to_numpy(), mean=p["mean"].to_numpy(), width=((p.hi - p.lo) / 2).to_numpy()), dtype="f8")
def line(n, s): print(f"{n:22s} bias {s['all']['bias']:+.3f} {[round(s[r]['bias'],3) for r in RULES]} | total {s['all']['total']:+.3f} | floor {s['all']['floor']:.3f} {[round(s[r]['floor'],3) for r in RULES]} | promise/₹10L {s['all']['promise']/1e5:.2f} lakh | views {s['all']['got']/1e5:.2f} lakh", flush=True)
if __name__ == "__main__":
    _, ev = frames(); F = {k: pd.read_parquet(DATA / f"v2/L4-{k}.parquet") for k in ev}
    base = misses(ev["h2"], F["h2"].mid.to_numpy(), F["h2"].sigma.to_numpy()) | dict(tau2=float(np.var(F["h2"].mid)), tilt=0., floor_q=.1, sims=500)
    z = np.load(DATA / "v2/L0-noise.npz"); noise = (z["miss"], z["w"])
    with get_context("fork").Pool(5) as pool:
        for name in ("plans_tune", "plans"):
            A, B = pools(ev[name], v1cols(pd.read_parquet(DATA / f"v2/L0-{name}.parquet"))), pools(ev[name], F[name]); print(name, len(A) * 4, "campaigns; ads in pools: v1 miss", round(float(np.median(np.concatenate([g.y - g.mid for *_, g in A]))), 3), "v2 miss", round(float(np.median(np.concatenate([g.y - g.mid for *_, g in B]))), 3))
            line("v1", summary(run(pool, A, "v1", noise)))
            for pull, sm in ((0, .5), (.3, .25), (1, .25), (1, .5), (2, .5)): line(f"v2 pull {pull} smear {sm}", summary(run(pool, B, "v2", base | dict(pull=pull, smear=sm))))
