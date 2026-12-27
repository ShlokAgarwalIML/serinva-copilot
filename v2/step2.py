import sys
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as GBM
from pipeline.model import weights
from .features import *
from .score import *
from .sponsored import EB
BASE = CORE + [f for f in NEW if f not in AGE]
if __name__ == "__main__":
    p = parts(pd.concat([load(), pd.read_parquet(DATA / "v2/eb-rows.parquet")], axis=1)); ev = {k: p[k][p[k].paid > 0] for k in ("h2", "dev")}
    new = lambda **k: GBM(**dict(max_iter=400, learning_rate=.05, min_samples_leaf=200, l2_regularization=5., random_state=0, early_stopping=False, loss="absolute_error") | k)
    tr = p["train"]; ad = tr[tr.paid > 0]; one = lambda t: weights(t)
    def show(n, P):
        np.savez(DATA / "v2" / f"s2-{n[:2]}.npz", **P)
        print(f"{n:44s} H2-2018 {point(ev['h2'], P['h2'])['mae']:.4f}   2019 {point(ev['dev'], P['dev'])['mae']:.4f}  small {point(ev['dev'], P['dev'])['small']:.4f}", flush=True)
    if sys.argv[1] == "0":
        show("a organic forecast only", {k: v.org for k, v in ev.items()}); show("b organic + shrunk gap, no trees", {k: v.org_plus_gap for k, v in ev.items()})
        m = new().fit(tr[BASE + EB], tr.y, sample_weight=weights(tr)); show("c all posts, stage-1 and gap as inputs", {k: m.predict(v[BASE + EB]) for k, v in ev.items()})
    else:
        m = new(max_iter=200).fit(ad[BASE + EB], ad.y - ad.org, sample_weight=weights(ad)); show("d organic + trees on the ad gap (ads only)", {k: v.org + m.predict(v[BASE + EB]) for k, v in ev.items()})
        m = new(max_iter=200).fit(ad[BASE + EB], ad.y, sample_weight=weights(ad)); show("e ads only, direct", {k: m.predict(v[BASE + EB]) for k, v in ev.items()})
