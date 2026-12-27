"""Steps 0 to 3 of the ladder: v1's own recipe and settings, with each step's inputs. Saves middle, range and average for ads and campaign pools."""
import sys, warnings
import numpy as np, pandas as pd
from pipeline.model import Model
from .features import *
from .families import frames
from .score import *
from .sponsored import EB
STEPS = {"0f": CORE, "1": CORE + [f for f in NEW if f not in AGE], "2": CORE + [f for f in NEW if f not in AGE] + EB, "3": CORE + NEW + EB}
if __name__ == "__main__":
    warnings.filterwarnings("ignore")
    t, ev = frames(); fix = lambda d: d.assign(cat=d.cat_h)
    for s in sys.argv[1:]:
        if s == "0":
            m = pd.read_pickle(DATA / "v1_frozen/model.pkl"); P = {k: m.predict(v) for k, v in ev.items()}
        else:
            m = Model(STEPS[s]).fit(fix(t), fix(ev["h2"])); P = {k: m.predict(fix(v)) for k, v in ev.items()}
        for k, v in P.items(): v.to_parquet(DATA / f"v2/L{s}-{k}.parquet")
        np.savez(DATA / f"v2/L{s}-noise.npz", miss=m.noise_[0], w=m.noise_[1])
        d = ev["dev"]; print(s, {k: round(float(v), 4) for k, v in (point(d, P["dev"].mid) | band(d, P["dev"].lo, P["dev"].hi)).items()}, flush=True)
