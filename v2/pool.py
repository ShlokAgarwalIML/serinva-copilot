"""Builds the creator pool the planner chooses from. Private table with every planning week (for tests), and the anonymous file the site ships.
No name, title, link or exact view count is written to app/. Usage: python -m v2.pool market   then   python -m v2.pool export"""
import json
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.audience import labels
from app.niches import NAMES
from pipeline.audit import audit
from pipeline.config import ROOT, TEST
from pipeline.export import rounded
from pipeline.pool import DATES
from .score import DATA, load
from .topics import DIM, EXTRA

V = [f"v{i}" for i in range(DIM)]
INDIA = .2                    # share of past titles that mention India; the dataset names no country
YOUNG, STRICT, SURE = .3, .15, .5          # chance of a mostly under-18 audience that rules a creator out for adult products; the stricter cut for adults-only products; chance needed to name a group
SIZE = 5000
NAMED, SEEN = .35, 5          # a word capitalised this often inside ordinary titles may be a name; nor do we trust one seen fewer times
FINE = set("acrylic aftercare apron banjo beach beets biotin blade blend blender botanical bronzers chess chia cleansers clock concealers crafting cranberry digital dining exfoliate flannel flooring garland garlic gelatin "
           "ginger glycolic grapefruit gymnastics headboard hyaluronic jelly keratin kettle keto lime loafers macaroni mango marinade mint mountain museum mustard notebook ocean orthodontist palette peppers printables pyjamas "
           "retinol salt serums shampoos silk sketchbook spectacles sportswear sunglass sunrise thyme tripods tweezers vanilla vineyard vitamin watch wellness woodworking yoga".split())      # everyday product words, read one by one


def pictures():
    """Topic shares, topic vectors and an age estimate for each creator and planning week."""
    t = pd.read_parquet(DATA / "v2/topics.parquet")
    v = t[V].to_numpy().copy()
    v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-9
    s = t[NAMES].to_numpy()
    s = s / np.maximum(s.sum(1, keepdims=True), .05)
    one = t.drop_duplicates("ch", keep="last").index
    r = Ridge(alpha=1.).fit(v[one], np.sqrt(s[one]))
    q = np.maximum(r.predict(v), 0) ** 2
    prof = .4 * s + .6 * q / q.sum(1, keepdims=True)         # word lists, smoothed by topic vectors, which match the labels better
    X = np.hstack([v, np.sqrt(prof), np.sqrt(t[EXTRA].to_numpy())])
    L, who = labels(), pd.read_parquet(DATA / "pool.parquet")[["alias", "ch"]]
    a = who.merge(t.assign(i=t.index).drop_duplicates("ch", keep="last")[["ch", "i"]], on="ch")
    y = np.array([{"K": "T"}.get(L[x]["viewers"], L[x]["viewers"]) for x in a.alias])      # only 3 children's channels: too few to learn alone
    m = make_pipeline(StandardScaler(), LogisticRegression(C=.02, max_iter=3000))
    cv = cross_val_predict(m, X[a.i], y, cv=StratifiedKFold(5, shuffle=True, random_state=0), method="predict_proba")
    c = list(np.unique(y))
    said = np.where(cv[:, c.index("T")] >= YOUNG, "T", np.where(cv.max(1) >= SURE, np.array(c)[cv.argmax(1)], "M"))
    named = (said != "M") & (y != "M")
    print(f"age estimate on creators it had not seen: under-18 channels caught {(said[y == 'T'] == 'T').mean():.0%}, adult channels wrongly called young {(said[np.isin(y, ['A', 'Y'])] == 'T').mean():.0%}, "
          f"right when a group is named {(said == y)[named].mean():.0%}, left unclear {(said == 'M').mean():.0%}")
    for cut in (.3, .2, .15, .1, .07):
        hit = cv[:, c.index("T")] >= cut
        print(f"  cut {cut}: under-18 channels caught {hit[y == 'T'].mean():.0%}, others lost {hit[y != 'T'].mean():.0%}")
    p = m.fit(X[a.i], y).predict_proba(X)
    age = np.where(p[:, c.index("T")] >= YOUNG, "T", np.where(p.max(1) >= SURE, np.array(c)[p.argmax(1)], "M"))
    age = np.where(prof[:, NAMES.index("kids")] >= .2, "K", age)
    mine = {r.ch: L[r.alias] for r in who.itertuples()}
    out = t[["ch", "cut", "n", "risky", "org", "india_talk"]].copy()
    out["age"] = [mine[c]["viewers"] if c in mine else x for c, x in zip(t.ch, age)]
    out["teen_risk"] = (p[:, c.index("T")] >= STRICT) & ~t.ch.isin(mine).to_numpy()      # labelled creators keep the label
    out["flag"] = [mine[c]["flag"] if c in mine else "risk" if x >= .1 else "" for c, x in zip(t.ch, t.risky)]
    return out, prof, v, r


def _next(a):
    """Views of the creator's next four ads, at least a week apart, from the planned one on. An ordinary post stands in when ads run out."""
    k, asks = a
    p = pq.read_table(DATA / "v2/parts" / f"{k}.parquet", columns=["ch", "date", "views", "paid"], filters=[("ch", "in", list(asks))]).to_pandas()
    p["day"] = p.date.to_numpy().astype("datetime64[D]").astype(int)
    out = []
    for ch, g in p.sort_values(["ch", "day"], kind="stable").groupby("ch"):
        day, view, paid = g.day.to_numpy(), g["views"].to_numpy(), g.paid.to_numpy()
        for cut, first in asks[ch]:
            got, d = [], first
            for _ in range(3):
                j = np.flatnonzero((day >= d + 7) & (day <= first + 120))
                if not len(j):
                    break
                j = j[paid[j]][0] if paid[j].any() else j[0]
                got.append(view[j])
                d = day[j]
            out.append((ch, cut, *got, *[np.nan] * (3 - len(got))))
    return out


def market():
    from zlib import crc32
    m, (pic, prof, vec, r) = pd.read_pickle(DATA / "v2/lean.pkl"), pictures()
    d = pd.concat([load("plans_tune"), load("plans")], ignore_index=True)
    d = d[d.subs.notna()].astype({"cut": int}).reset_index(drop=True)
    f = m.predict(d)
    o = pd.DataFrame(dict(ch=d.ch, cut=d.cut, cat=d.cat_h.astype(int), usual=np.exp(d.base.astype(float)), subs=np.exp(d.subs.astype(float)), mid=f.mid, sigma=f.sigma, last5=d.last5,
                          real=np.exp(d.base.astype(float) + d.y)))
    asks = {}
    for ch, cut, day in zip(d.ch, d.cut, d.day.astype(int)):
        asks.setdefault(crc32(ch.encode()) % 64, {}).setdefault(ch, []).append((cut, day))
    with get_context("fork").Pool(8) as pool:
        nx = pd.DataFrame([x for q in pool.imap(_next, asks.items()) for x in q], columns=["ch", "cut", "real2", "real3", "real4"])
    o = o.merge(nx, on=["ch", "cut"]).merge(pic.assign(at=np.arange(len(pic))), on=["ch", "cut"])
    news = np.array(["News" in x or "Nonprofit" in x for x in pd.read_parquet(DATA / "cats.parquet")["cat"]])
    o["flag"] = np.where((o.flag == "") & news[o["cat"]], "org", o.flag)
    np.savez(DATA / "v2/pictures.npz", prof=prof[o["at"]].astype("f4"), vec=vec[o["at"]].astype("f4"), coef=r.coef_, bias=r.intercept_)
    o.drop(columns="at").to_parquet(DATA / "v2/market.parquet", index=False)
    print(o.shape, o.age.value_counts(normalize=True).round(2).to_dict(), o.flag.value_counts(normalize=True).round(3).to_dict(), "repeat posts found", o[["real2", "real3", "real4"]].notna().mean().round(2).to_dict())


def scout():
    """Trend Scout's topics for each planning week, most promising first, from what was known that week."""
    from pipeline.features import day_number
    from pipeline.trends import COLS, fit
    t = pd.read_parquet(DATA / "trends.parquet")
    f = t.assign(f=t[COLS].to_numpy() @ fit(t, day_number(TEST)))
    return {day: f[f.t == f.t[f.t <= day].max()].sort_values("f", ascending=False).topic.tolist() for day in DATES}


def export():
    o, z, w = pd.read_parquet(DATA / "v2/market.parquet"), np.load(DATA / "v2/pictures.npz"), np.load(DATA / "v2/words.npz")
    n = o[o.cut.isin(DATES)].groupby("ch").cut.nunique()
    main = o[o.cut.isin(DATES)].assign(k=lambda x: z["prof"][x.index].argmax(1)).drop_duplicates("ch").set_index("ch").k
    keep = list(n[n >= 2].index)
    common = main[keep].value_counts()                     # rare subjects first, then at random; results play no part
    rest = pd.DataFrame({"k": main.drop(keep).map(common).fillna(0), "r": np.random.default_rng(5).random(len(main) - len(keep))}, index=main.drop(keep).index)
    keep = sorted(keep + list(rest.sort_values(["k", "r"]).index[:SIZE - len(keep)]))
    ids = {c: f"C{1001 + i}" for i, c in zip(np.random.default_rng(27).permutation(len(keep)), keep)}
    weekly = pd.read_parquet(DATA / "weekly.parquet", filters=[("ch", "in", keep)]).dropna()
    weekly["day"] = weekly.week.to_numpy().astype("datetime64[D]").astype(int)
    W = {c: (g.day.to_numpy(), g.subs.to_numpy(), g["views"].to_numpy()) for c, g in weekly.groupby("ch")}
    tips, weeks, prof, vec = scout(), [], [], []
    for day in DATES:
        g = o[(o.cut == day) & o.ch.isin(ids)].assign(id=lambda x: x.ch.map(ids)).sort_values("id")
        usual = [rounded(x, 2) for x in g.usual]
        real = [[rounded(x, 2) for x in r if x == x] for r in g[["real", "real2", "real3", "real4"]].to_numpy()]
        weeks.append({"day": day, "scout": tips[day], "id": g.id.tolist(), "usual": usual, "mid": g.mid.round(3).tolist(), "sigma": g.sigma.round(3).tolist(), "subs": [rounded(x, 2) for x in g.subs],
                      "age": "".join(g.age), "flag": [{"": 0, "org": 1, "risk": 2}[x] for x in g.flag], "teen": g.teen_risk.astype(int).tolist(), "india": (g.india_talk >= INDIA).astype(int).tolist(), "jump": [int(audit(W.get(c), day)["flag"]) for c in g.ch], "real": real})
        prof.append(np.round(z["prof"][g.index] * 200).clip(0, 255).astype("u1"))
        v = z["vec"][g.index]
        vec.append(np.round(v / np.abs(v).max(1, keepdims=True) * 127).astype("i1"))
    out = ROOT / "app/data"
    (out / "pool.json").write_text(json.dumps(weeks, separators=(",", ":")))
    # everyday words only: in the dictionary in small letters, give or take an ordinary ending, and never a first name
    lines = open("/usr/share/dict/words").read().split()
    plain, names = {x for x in lines if x[0].islower()}, {x.lower() for x in open("/usr/share/dict/propernames").read().split()}
    base = lambda x: {x} | {x[:-len(e)] + r for e, r in (("s", ""), ("es", ""), ("ies", "y"), ("ed", ""), ("ed", "e"), ("ing", ""), ("ing", "e")) if x.endswith(e) and len(x) - len(e) > 3}
    use = np.array([len(x) > 3 and x.isalpha() and bool(base(x) & plain) and not base(x) & names for x in w["vocab"]])
    c_ = np.load(DATA / "v2/case.npz")
    use &= np.isin(w["vocab"], list(FINE)) | ((c_["seen"] >= SEEN) & (c_["big"] < NAMED * np.maximum(c_["seen"], 1)))
    wv = (w["comp"].T * w["idf"][:, None])[use]
    k = pd.read_pickle(DATA / "v2/lean.pkl").plan_
    o_ = np.argsort(k["miss"])
    c = np.cumsum(np.asarray(k["miss_w"])[o_])
    miss = np.asarray(k["miss"])[o_][np.searchsorted(c, (np.arange(2000) + .5) / 2000 * c[-1])]
    np.savez_compressed(out / "topics.npz", prof=np.vstack(prof), vec=np.vstack(vec), words=np.array(w["vocab"][use]), wvec=np.round(wv / np.abs(wv).max() * 32767).astype("i2"), coef=z["coef"].astype("f4"), bias=z["bias"].astype("f4"),
                        miss=miss.astype("f4"), shock=np.asarray(k["shock"], "f4"), shock_w=np.asarray(k["shock_w"], "f4"), floor_q=k["floor_q"])
    print(len(ids), "creators,", [len(x["id"]) for x in weeks], "a week,", o[o.ch.isin(ids)].drop_duplicates("ch")["cat"].nunique(), "categories,", use.sum(), "words,", round((out / "pool.json").stat().st_size / 1e6, 2), "+", round((out / "topics.npz").stat().st_size / 1e6, 2), "MB")


if __name__ == "__main__":
    for s in sys.argv[1:]:
        globals()[s]()
