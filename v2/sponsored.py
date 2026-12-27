"""Stage 1: what an unpaid post would get. Stage 2: how much this creator's ads usually fall short of that, pulled towards similar creators when there are few ads.
Stage 1 is always predicted by a model that never saw the creator. Only ads live on the planning day count. Priors come from ads before July 2018."""
from zlib import crc32

import lightgbm as lgb
import numpy as np
import pandas as pd

from pipeline.model import weights
from .features import AGE, CORE, NEW
from .score import DATA, T0, load

NOT_ADS = [f for f in CORE + NEW if f not in {"paid", "paid_lift", "paid_n", "ad_load", "ads_since", "ad_last", "ad_half_life", "ad_gap", "d_ad_ratio", "ad_topic", "ad_about", "ad_top_note", "ad_all", "ad_90", "ad_sd", *AGE}]
EB = ["org", "eb_gap", "eb_prior", "eb_n", "eb_recent", "org_plus_gap"]
FOLDS = 5
fold = lambda ch: ch.map({c: crc32(c.encode()) % FOLDS for c in ch.unique()}).to_numpy()


def organic(rows, *frames):
    tr = rows[(rows.day < T0) & (rows.paid == 0)]
    tr = tr.assign(f=fold(tr.ch))
    out = [np.zeros(len(d)) for d in frames]
    where = [fold(d.ch) for d in frames]
    for k in range(FOLDS):
        t = tr[tr.f != k]
        m = lgb.LGBMRegressor(objective="l1", n_estimators=400, learning_rate=.06, num_leaves=63, min_child_samples=200, reg_lambda=5, colsample_bytree=.6, verbose=-1, seed=0).fit(t[NOT_ADS], t.y, sample_weight=weights(t))
        for o, w, d in zip(out, where, frames):
            o[w == k] = m.predict(d.loc[w == k, NOT_ADS])
    return out


def groups(d, edges):
    size = np.searchsorted(edges, d.base.to_numpy())
    pace = np.searchsorted([3, 10, 30], d.n30.to_numpy())
    c = d.cat_h.to_numpy().astype(int)
    return c, c * 100 + size, c * 1000 + size * 10 + pace


def shrink(rows, org, frames, orgs):
    ads = rows.assign(r=rows.y - org)[rows.paid > 0].sort_values(["ch", "day"], kind="stable")
    ads["r"] = ads.r.clip(-3, 3)
    past = ads[ads.day < T0]
    edges = np.quantile(past.groupby("ch").base.median(), np.arange(.1, 1, .1))
    # noise within creators and spread between them, by moments
    g = past.groupby("ch").r.agg(["mean", "var", "size"])
    g2 = g[g["size"] > 1]
    s2 = np.average(g2["var"], weights=g2["size"] - 1)
    tau2 = max(np.var(g2["mean"]) - (s2 / g2["size"]).mean(), 1e-3)
    k = s2 / tau2
    # prior of a group: average of its creators, pulled towards the wider group; a creator never informs their own prior
    pc = past.assign(**dict(zip(("a", "b", "c"), groups(past, edges)))).groupby("ch").agg(r=("r", "mean"), a=("a", "last"), b=("b", "last"), c=("c", "last"))
    S = {l: pc.groupby(l).r.agg(["sum", "size"]) for l in "abc"}
    total = (pc.r.sum(), len(pc))
    hist = {c: (v.day.to_numpy(), v.r.to_numpy()) for c, v in ads.groupby("ch")}
    out = []
    for d, o in zip(frames, orgs):
        own = d.ch.map(pc.r)
        mu = (total[0] - own.fillna(0)) / (total[1] - own.notna())
        for l, key in zip("abc", groups(d, edges)):
            mine = own.notna() & (d.ch.map(pc[l]).to_numpy() == key)
            s = pd.Series(key).map(S[l]["sum"]).fillna(0).to_numpy() - np.where(mine, own.fillna(0), 0)
            n = pd.Series(key).map(S[l]["size"]).fillna(0).to_numpy() - mine.to_numpy()
            mu = (s + 20 * mu) / (n + 20)
        n, m, rec = np.zeros(len(d)), np.zeros(len(d)), np.full(len(d), np.nan)
        for i, (c, cut) in enumerate(zip(d.ch.to_numpy(), d.cut.to_numpy())):
            if c in hist and (j := np.searchsorted(hist[c][0], cut, side="right")):
                r = hist[c][1][:j][-30:]
                w = .5 ** (np.arange(len(r))[::-1] / 8)
                n[i], m[i], rec[i] = w.sum() ** 2 / (w * w).sum(), (w * r).sum() / w.sum(), r[-3:].mean()
        mu = np.asarray(mu)
        gap = (n * m + k * mu) / (n + k)
        out.append(pd.DataFrame({"org": o, "eb_gap": gap, "eb_prior": mu, "eb_n": n, "eb_recent": rec, "org_plus_gap": o + gap}, index=d.index))
    print(f"one ad's noise {s2**.5:.2f}, real spread between creators {tau2**.5:.2f}, so {k:.1f} ads outweigh the group; average gap {total[0]/total[1]:+.3f}")
    return out


if __name__ == "__main__":
    names = ("rows", "plans", "plans_tune")
    F = [load(n) for n in names]
    O = organic(F[0], *F)
    for n, e in zip(names, shrink(F[0], O[0], F, O)):
        e.astype("f4").to_parquet(DATA / "v2" / f"eb-{n}.parquet")
