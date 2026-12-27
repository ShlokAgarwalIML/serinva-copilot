"""Lean v2, the version we ship: past-only inputs, one LightGBM forecast, ranges sized to each creator, honest campaign totals.
Trained on posts before July 2018, adjusted on ads from H2 2018. Run once: python -m v2.model"""
import pickle

import lightgbm as lgb
import numpy as np
import pandas as pd

from pipeline.model import Model as V1, weights
from .campaigns import misses
from .features import AGE, CORE, NEW
from .score import DATA, cw, load, parts, wq
from .sponsored import fold

X = CORE + [f for f in NEW if f not in AGE]
PLAN = dict(tau2=1., tilt=0., pull=0, smear=.5, floor_q=.1)      # chosen on 2018 campaigns: the most views


def trees(t, w, y=None, obj="l1", seed=0, n=900):
    return lgb.LGBMRegressor(objective=obj, n_estimators=n, learning_rate=.03, num_leaves=47, min_child_samples=300, reg_lambda=10, colsample_bytree=.4,
                             subsample=.7, subsample_freq=1, seed=seed, verbose=-1).fit(t[X], t.y if y is None else y, sample_weight=w)


class Lean:
    def fit(self, t, h):
        w, o, k = weights(t), np.zeros(len(t)), fold(t.ch)
        self.mid_ = [trees(t, w, seed=s) for s in (0, 1)]
        for i in range(3):                       # how big misses get, learned from creators the forecast had not seen
            g = k % 3 == i
            o[g] = trees(t[~g], weights(t[~g]), n=300).predict(t.loc[g, X])
        self.size_ = trees(t, w, (t.y - o).abs().clip(upper=3), "l2", n=300)
        w = cw(h)
        self.shift_ = wq(h.y.to_numpy() - self._mid(h), w, .5)
        r, s = h.y.to_numpy() - self._mid(h) - self.shift_, self._size(h)
        self.low_, self.up_ = wq(-r / s, w, .9), wq(r / s, w, .9)          # conformal: a tenth of H2 2018 ads beyond each side
        p = self.predict(h)
        self.plan_ = PLAN | misses(h, p.mid.to_numpy(), p.sigma.to_numpy())
        return self

    def _mid(self, d):
        return np.mean([m.predict(d[X]) for m in self.mid_], 0)

    def _size(self, d):
        return np.maximum(self.size_.predict(d[X]), .15)

    def predict(self, d):
        m, s = self._mid(d) + self.shift_, self._size(d)
        lo, hi = m - self.low_ * s, m + self.up_ * s
        return pd.DataFrame(dict(mid=m, lo=lo, hi=hi, sigma=(hi - lo) / 2.563), index=d.index)


if __name__ == "__main__":
    from v2.model import Lean as Saved
    p = parts(load())
    t, h = p["train"], p["h2"][p["h2"].paid > 0]
    (DATA / "v2/lean.pkl").write_bytes(pickle.dumps(Saved().fit(t, h)))
    fix = lambda d: d.assign(cat=d.cat_h)
    (DATA / "v2/v1_fair.pkl").write_bytes(pickle.dumps(V1(CORE).fit(fix(t), fix(h))))      # v1's recipe without the unmade video
