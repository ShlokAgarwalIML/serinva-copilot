"""Only what earned its place: past-only features, LightGBM, creator-sized ranges, Step 5 totals."""
import numpy as np
from pipeline.model import weights
from . import families as f
from .score import *
if __name__ == "__main__":
    f.X = [x for x in f.X if x not in f.EB]; t, ev = f.frames(); w = weights(t); ms = [f.lgbm(t, w, seed=s) for s in (0, 1)]; s = f.f_size(t, w)
    for k, v in ev.items():
        np.save(DATA / f"v2/p-leanmid-{k}.npy", np.mean([m.predict(v[f.X]) for m in ms], 0)); np.save(DATA / f"v2/p-leansize-{k}.npy", s["size"](v[f.X])); np.save(DATA / f"v2/p-leanmean-{k}.npy", s["mean"](v[f.X]))
