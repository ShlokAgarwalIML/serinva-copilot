"""Which groups of past-only features help? Trained before July 2018, chosen on H2 2018, 2019 shown beside it."""
import json, sys, time
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as GBM
from pipeline.model import weights
from .features import *
from .score import *

SETS = {"v1 inputs": V1, "v1 without the unmade video": CORE, "+horizons": CORE + HORIZON, "+lengths": CORE + LENGTH, "+cadence": CORE + CADENCE,
        "+topics": CORE + TOPIC, "+ad style": CORE + ADS, "+title vectors": CORE + EMB, "all": CORE + HORIZON + LENGTH + CADENCE + TOPIC + ADS + EMB,
        "all, no vectors": CORE + HORIZON + LENGTH + CADENCE + TOPIC + ADS}
if __name__ == "__main__":
    p = parts(load()); tr = p["train"]; w = weights(tr); ev = {k: p[k][p[k].paid > 0] for k in ("h2", "dev")}
    for n in list(SETS)[int(sys.argv[1])::2]:
        t = time.time()
        m = GBM(max_iter=400, learning_rate=.05, min_samples_leaf=200, l2_regularization=5., random_state=0, early_stopping=False, loss="absolute_error").fit(tr[SETS[n]], tr.y, sample_weight=w)
        P = {k: m.predict(v[SETS[n]]) for k, v in ev.items()}
        np.savez(DATA / "v2" / f"s1-{list(SETS).index(n)}.npz", **P)
        print(f"{n:30s} H2-2018 {point(ev['h2'], P['h2'])['mae']:.4f}   2019 {point(ev['dev'], P['dev'])['mae']:.4f}   {time.time()-t:.0f}s", flush=True)
