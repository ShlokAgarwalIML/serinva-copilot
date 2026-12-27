"""Does the gain survive if only videos already 30+ days old on the planning day may be used? Their view counts had mostly settled by then."""
import numpy as np, pandas as pd
from pipeline.model import weights
from . import families as f
from .score import *
d = load("rows-mature30"); p = parts(d); t = p["train"]; f.X = [x for x in f.X if x not in f.EB]; m = f.lgbm(t, weights(t)); v = p["dev"][p["dev"].paid > 0]; g = m.predict(v[f.X])
print("ads", len(v), "error", round(point(v, g)["mae"], 4), "usual views", round(point(v, 0 * v.y)["mae"], 4), "cut", np.round(gain(v, g, 0 * v.y), 4), "vs last 5", np.round(gain(v, g, v.last5), 4))
