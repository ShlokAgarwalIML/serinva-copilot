"""Influencer Intel: how a creator's next post should do against their own usual views."""
import pickle

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as GBM

from .config import DATA
from .features import FEATURES, split

CAP = 20.0   # one viral post may count for at most 20x usual when learning averages


def weights(d):
    """Every creator counts equally; a paid post counts ten times, because ads are what we sell."""
    w = np.where(d.paid > 0, 10.0, 1.0)
    return w / pd.Series(w, index=d.index).groupby(d.ch).transform("sum").to_numpy()


def wquantile(x, w, q):
    o = np.argsort(x)
    c = np.cumsum(w[o])
    return x[o][min(np.searchsorted(c, q * c[-1]), len(x) - 1)]


class Model:
    def __init__(self, features=FEATURES, **kw):
        self.f = list(features)
        self.kw = dict(max_iter=400, learning_rate=.05, min_samples_leaf=200, l2_regularization=5.0,
                       random_state=0, early_stopping=False) | kw

    def fit(self, train, tune):
        w = weights(train)
        g = lambda y=train.y, **k: GBM(**self.kw, **k).fit(train[self.f], y, sample_weight=w)
        self.mid_ = g(loss="absolute_error")
        self.lo_, self.hi_ = g(loss="quantile", quantile=.1), g(loss="quantile", quantile=.9)
        self.mean_ = g(np.minimum(np.exp(train.y), CAP), loss="poisson")
        self.big_ = train.groupby("cat").base.quantile(.9).to_dict()
        return self.calibrate(tune)

    def _group(self, d):
        """Category, and whether the creator is among its biggest tenth."""
        return list(zip(d["cat"], d.base > d["cat"].map(self.big_).fillna(np.inf)))

    def _shift(self, d):
        return np.array([self.shift_.get(k, 0.0) for k in self._group(d)])

    def calibrate(self, tune):
        """Corrections learned on later ads by the period's creators, after the trees are fixed."""
        ads = tune[tune.paid > 0]
        wa = weights(ads)
        miss = pd.Series((ads.y - self.mid_.predict(ads[self.f])).to_numpy()).groupby(pd.MultiIndex.from_tuples(self._group(ads)).to_flat_index().to_numpy())
        # only ever downwards, because the plan promises a floor; small groups barely move
        self.shift_ = {k: min(0.0, float(v.median() * len(v) / (len(v) + 100))) for k, v in miss}
        move = self._shift(ads)
        lo, hi = self.lo_.predict(ads[self.f]) + move, self.hi_.predict(ads[self.f]) + move
        self.widen_ = wquantile(np.maximum(lo - ads.y, ads.y - hi).to_numpy(), wa, .8)
        m = self.mean_.predict(ads[self.f]) * np.exp(move)
        self.scale_ = np.average(np.minimum(np.exp(ads.y), CAP), weights=wa) / np.average(m, weights=wa)
        p = self.predict(ads)       # misses in units of each creator's own range, so steady creators stay steady
        self.noise_ = (((ads.y - p.mid) / ((p.hi - p.lo) / 2)).clip(-3, 3).to_numpy(), wa / wa.sum())
        return self

    def predict(self, d):
        X, move = d[self.f], self._shift(d)
        mid = self.mid_.predict(X) + move
        lo = np.minimum(self.lo_.predict(X) + move - self.widen_, mid)
        hi = np.maximum(self.hi_.predict(X) + move + self.widen_, mid)
        return pd.DataFrame({"mid": mid, "mean": np.log(self.mean_.predict(X) * self.scale_) + move, "lo": lo, "hi": hi},
                            index=d.index)

    def save(self, path=DATA / "model.pkl"):
        path.write_bytes(pickle.dumps(self))


if __name__ == "__main__":
    from pipeline.model import Model as Saved   # so the saved file does not point at __main__
    s = split(pd.read_parquet(DATA / "rows.parquet"))
    Saved().fit(s["train"], s["tune"]).save()
