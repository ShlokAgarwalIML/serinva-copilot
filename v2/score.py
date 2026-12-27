"""Scores for the ablation ladder: ads by open creators, every creator counting once. Same formulas as v1."""
import numpy as np
import pandas as pd

from pipeline.config import DATA, TEST, TUNE
from pipeline.features import day_number

T0, T1 = day_number(TUNE), day_number(TEST)


def load(name="rows", which="open"):
    from pipeline.config import is_locked
    d = pd.read_parquet(DATA / ("v2" if which == "open" else "v2_locked") / f"{name}.parquet")
    early = set(pd.read_parquet(DATA / "early.parquet").ch)
    assert all(is_locked(c, c in early) == (which == "locked") for c in d.ch.unique()), "creators from the wrong set"
    return d


def parts(d):
    return {"train": d[d.day < T0], "h2": d[(d.cut >= T0) & (d.day < T1)], "dev": d[d.cut >= T1]}


def cw(d):
    return (1 / d.groupby("ch").ch.transform("size")).to_numpy()


def wq(x, w, q):
    o = np.argsort(x)
    c = np.cumsum(w[o])
    return float(np.asarray(x)[o][min(np.searchsorted(c, q * c[-1]), len(o) - 1)])


def point(d, mid):
    """d = ads only."""
    w, e = cw(d), np.abs(d.y.to_numpy() - np.asarray(mid))
    small = d.base.to_numpy() < SMALL
    return dict(mae=np.average(e, weights=w), miss=np.exp(wq(e, w, .5)), in2=np.average(e < np.log(2), weights=w),
                small=np.average(e[small], weights=w[small]))


def band(d, lo, hi):
    w, y = cw(d), d.y.to_numpy()
    lo, hi = np.asarray(lo), np.asarray(hi)
    return dict(cover=np.average((y >= lo) & (y <= hi), weights=w), width=np.average(hi - lo, weights=w), crossed=int((hi < lo).sum()))


def gain(d, a, b, n=2000, seed=0):
    """Error cut of a against b, with a 95% interval from resampling creators."""
    f = lambda m: pd.Series(np.abs(d.y.to_numpy() - np.asarray(m)), d.ch.to_numpy()).groupby(level=0).mean().to_numpy()
    x, y, r = f(a), f(b), np.random.default_rng(seed)
    s = [1 - x[i].mean() / y[i].mean() for i in (r.integers(0, len(x), len(x)) for _ in range(n))]
    return [1 - x.mean() / y.mean(), *np.quantile(s, [.025, .975])]


SMALL = np.log(5000)     # creators whose usual video gets under 5,000 views
