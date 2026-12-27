import sys
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as GBM
from pipeline.model import weights
from .features import *
from .score import *
from .step2 import BASE
if __name__ == "__main__":
    p = parts(load()); tr = p["train"]; ev = {k: p[k][p[k].paid > 0] for k in ("h2", "dev")}
    new = lambda: GBM(max_iter=400, learning_rate=.05, min_samples_leaf=200, l2_regularization=5., random_state=0, early_stopping=False, loss="absolute_error")
    def show(n, P):
        d = ev["dev"]; a = np.exp(d.age)
        print(f"{n:46s} H2-2018 {point(ev['h2'], P['h2'])['mae']:.4f}   2019 {point(d, P['dev'])['mae']:.4f} | 180+ days old {point(d[a>=180], P['dev'][a>=180])['mae']:.4f}  under 180 {point(d[a<180], P['dev'][a<180])['mae']:.4f} | bias old {np.median((d.y-P['dev'])[a>=180]):+.3f} young {np.median((d.y-P['dev'])[a<180]):+.3f}", flush=True)
    if sys.argv[1] == "0":
        z = [np.load(DATA / "v2" / f) for f in ("s1-8.npz", "s2-c .npz", "s2-d .npz", "s2-e .npz", "s1-0.npz", "s1-1.npz")]
        show("v1", z[4]); show("v1 without unmade video", z[5]); show("step 1", z[0])
        for n, i in (("blend: step 1 + c", (0, 1)), ("blend: step 1 + d", (0, 2)), ("blend: step 1 + c + d + e", (0, 1, 2, 3))): show(n, {k: np.mean([z[j][k] for j in i], 0) for k in ev})
        # how much the final count rises with age, same creator, unpaid posts: ages seen in training vs in testing
        o = tr[tr.paid == 0]; print("ages in training, days:", np.exp(o.age.quantile([0, .5, 1])).round().tolist(), " in 2019:", np.exp(ev['dev'].age.quantile([0, .5, 1])).round().tolist())
        x = (o.age - o.age_hist); x = x - x.groupby(o.ch).transform("mean"); y = o.y - o.y.groupby(o.ch).transform("mean"); print("slope of log views on log age (training)", round(float((x*y).sum()/(x*x).sum()), 3))
    else:
        f = BASE + AGE; m = new().fit(tr[f], tr.y, sample_weight=weights(tr)); show("age as an input", {k: m.predict(v[f]) for k, v in ev.items()})
        # straight-line age effect inside creators, removed from the target and put back at the age of the video being predicted
        o = tr[tr.paid == 0]; x = o.age - o.age_hist; xc = x - x.groupby(o.ch).transform("mean"); yc = o.y - o.y.groupby(o.ch).transform("mean"); b = float((xc*yc).sum()/(xc*xc).sum())
        rel = lambda v: v.age - v.age_hist
        m = new().fit(tr[BASE], tr.y - b * rel(tr), sample_weight=weights(tr)); show(f"age taken out of the target (slope {b:+.2f})", {k: m.predict(v[BASE]) + b * rel(v) for k, v in ev.items()})
