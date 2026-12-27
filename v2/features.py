"""v2 rows. Same posts and planning days as v1, so the two can be compared post by post.
Everything comes from posts already live on the planning day. The target video's own title, tags, length and category are never read."""
import os
import re
import sys
from multiprocessing import Pool
from zlib import crc32

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import HashingVectorizer

from pipeline.config import DATA, GAP, LAST, TEST, TUNE
from pipeline.features import EPOCH, FEATURES as V1, MIN_PAST, PER_CREATOR, creator_rows, day_number, kind

SET = os.environ.get("V2_SET", "open")            # "locked" is used once, by v2.final
OPEN = DATA / "v2"
OUT, PARTS, DIM = OPEN if SET == "open" else DATA / "v2_locked", 64, 24
MATURE = int(os.environ.get("MATURE", 0))     # robustness test: only use videos already this many days old on the planning day
TAG = f"-mature{MATURE}" if MATURE else ""
TARGET_ONLY = ["cat", "kind", "kind_lift", "kind_n", "kind_share", "weekday"]     # v1 inputs that read the unmade video
CORE = [f for f in V1 if f not in TARGET_ONLY]
HORIZON = ["m14", "m30", "m90", "m365", "trim20", "trim50", "ew30", "ew90", "slope10", "slope20", "slope90", "prev20", "mad20", "top3"]
LENGTH = ["d_med", "d_iqr", "d_short", "d_long", "d_ad_ratio", "d_pull"]
CADENCE = ["n30", "n90", "n365", "gap_med", "gap_max", "hiatus", "burst"]
TOPIC = ["cat_h", "cat_same", *(f"k{i}" for i in range(6)), "topic_drift", "ad_topic"]
ADS = ["ad_about", "ad_top_note", "ad_all", "ad_90", "ad_sd"]
AGE = ["age", "age_hist"]
EMB = [f"e{i}" for i in range(DIM)]
NEW = HORIZON + LENGTH + CADENCE + TOPIC + ADS + AGE + EMB
_vec = HashingVectorizer(n_features=1 << 16, alternate_sign=False, ngram_range=(1, 2), norm="l2", stop_words="english")
_idf = _svd = None


def text(t):
    return (t.title.fillna("") + " " + t.title.fillna("") + " " + t.tags.fillna("").str.replace(r"[,|\"\[\]]", " ", regex=True)).tolist()


def partition():
    f = pq.ParquetFile(OUT / "posts.parquet")
    (OUT / "parts").mkdir(exist_ok=True)
    ws, where = [None] * PARTS, {}
    for i in range(f.num_row_groups):
        t = f.read_row_group(i)
        d = t["ch"].to_pylist()
        k = np.array([where.setdefault(c, crc32(c.encode()) % PARTS) for c in d])
        for p in np.unique(k):
            ws[p] = ws[p] or pq.ParquetWriter(OUT / "parts" / f"{p}.parquet", t.schema)
            ws[p].write_table(t.filter(pa.array(k == p)))
    [w.close() for w in ws if w]


def fit_text():
    """Learned on titles posted before July 2018 only."""
    assert SET == "open", "title vectors are learned on open creators only"
    s = pd.concat([pd.read_parquet(OUT / "parts" / f"{p}.parquet", columns=["date", "title", "tags"]).pipe(lambda d: d[d.date < TUNE.isoformat()]).sample(8000, random_state=p) for p in range(0, PARTS, 2)])
    X = _vec.transform(text(s))
    idf = np.log((1 + X.shape[0]) / (1 + np.asarray((X > 0).sum(0)).ravel())) + 1
    svd = TruncatedSVD(DIM, random_state=0).fit(X.multiply(idf).tocsr())
    np.savez(OPEN / "text.npz", idf=idf.astype("f4"), comp=svd.components_.astype("f4"))


def embed(p):
    X = _vec.transform(text(p)).multiply(_idf).tocsr() @ _svd.T
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-6)


def slope(x, y):
    x = x - x.mean()
    v = (x * x).sum()
    return float(np.clip((x * y).sum() / v, -3, 3)) if v > 1e-3 else 0.0     # same-day posts carry no trend


def extra(i, cut, day, lv, paid, style, note, cat, kinds, dur, crawl, E):
    j = np.searchsorted(day, cut, side="right")
    a = max(0, j - 20)
    h, base, dd = lv[a:j], np.median(lv[a:j]), cut - day[:j]
    win = lambda n: np.searchsorted(day, cut - n, side="right")
    med = lambda n: np.median(lv[win(n):j]) - base if win(n) < j else np.nan
    trim = lambda x: np.sort(x)[len(x) // 10: len(x) - len(x) // 10].mean() - base
    b = max(0, j - 200)
    ew = lambda n: np.average(lv[b:j], weights=.5 ** ((dd[b:] - dd[-1]) / n)) - base
    q = win(90) if j - win(90) >= 4 else max(0, j - 4)
    hor = [med(14), med(30), med(90), med(365), trim(h), trim(lv[max(0, j - 50):j]), ew(30), ew(90), slope(np.arange(min(10, j)) * 1., lv[max(0, j - 10):j]),
           slope(np.arange(len(h)) * 1., h), slope(day[q:j] / 30., lv[q:j]), np.median(lv[max(0, j - 40):a]) - base if a else np.nan,
           np.median(np.abs(h - base)), np.sort(h)[-3:].mean() - base]
    ld, ip = np.log(dur[:j] + 1), np.flatnonzero(paid[:j])
    l20, last_ads, org = ld[a:], ip[-10:], np.flatnonzero(~paid[max(0, j - 60):j]) + max(0, j - 60)
    c = max(0, j - 40)
    qs = np.quantile(l20, [.25, .5, .75])
    length = [qs[1], qs[2] - qs[0], (dur[a:j] < 240).mean(), (dur[a:j] > 1200).mean(),
              np.median(ld[last_ads]) - np.median(ld[org]) if len(ip) and len(org) else np.nan, slope(ld[c:], lv[c:j]) if j - c > 5 else np.nan]
    n30, n90, n365 = j - win(30), j - win(90), j - win(365)
    gaps = np.diff(day[a:j])
    gm = np.median(gaps)
    cad = [n30, n90, n365, gm, gaps.max(), (dd[-1] + 1) / (gm + 1), (n30 + 1) / (n90 / 3 + 1)]
    m = E[a:j].mean(0)
    cos = lambda x, y: float(x @ y / max(np.linalg.norm(x) * np.linalg.norm(y), 1e-6))
    top = [cat[j - 1], (cat[a:j] == cat[j - 1]).mean(), *(np.bincount(kinds[a:j], minlength=6) / len(h)),
           cos(E[j - 5:j].mean(0), E[a:j - 5].mean(0)), cos(E[last_ads].mean(0), E[org].mean(0)) if len(ip) and len(org) else np.nan]
    ads = [(style[last_ads] == 2).mean() if len(ip) else np.nan, note[last_ads].mean() if len(ip) else np.nan, len(ip), (ip >= win(90)).sum(), lv[last_ads].std() if len(ip) > 1 else np.nan]
    age = [np.log(crawl[i] - day[i]), np.median(np.log(crawl[a:j] - day[a:j]))]
    return [*hor, *length, *cad, *top, *ads, *age, *m]


def one(ch, p, E, w, asks):
    day, views, paid = p.day.to_numpy(), p.views.to_numpy(), p.paid.to_numpy()
    cat, kinds = p["cat"].to_numpy(), p.kind.to_numpy()
    r = creator_rows(day, views, paid, cat, kinds, w, asks)
    if not r:
        return None
    lv, args = np.log(views), (p["style"].to_numpy(), p.early_note.to_numpy(), cat, kinds, p.dur.to_numpy(), p.crawl_day.to_numpy(), E)
    x = np.array([[*f, *extra(i, cut, day, lv, paid, *args), y, day[i], cut, args[5][i]] for i, cut, f, y in r], dtype="f8")
    return pd.DataFrame(x, columns=[*V1, *NEW, "y", "day", "cut", "crawl"]).assign(ch=ch)


def part(k):
    global _idf, _svd
    z = np.load(OPEN / "text.npz")
    _idf, _svd = z["idf"], z["comp"]
    p = pd.read_parquet(OUT / "parts" / f"{k}.parquet")
    for a, b in (("day", "date"), ("crawl_day", "crawl")):
        p[a] = p[b].to_numpy().astype("datetime64[D]").astype(int)
    p = p.sort_values(["ch", "day"], kind="stable", ignore_index=True)
    p["kind"] = p.title.map(kind)
    p["cat"] = p["cat"].map({c: i for i, c in enumerate(pd.read_parquet(DATA / "cats.parquet")["cat"])})
    E = embed(p)
    w = pd.read_parquet(DATA / "weekly.parquet", filters=[("ch", "in", list(p.ch.unique()))]).dropna()
    w["day"] = w.week.to_numpy().astype("datetime64[D]").astype(int)
    W = {c: (g.day.to_numpy(), g.subs.to_numpy(), g.views.to_numpy()) for c, g in w.groupby("ch")}
    weeks = lambda s, e: list(range(day_number(s), day_number(e) - GAP - 28 + 2, 7))
    out = {"rows": [], "plans": [], "plans_tune": []}
    for ch, g in p.groupby("ch"):
        day, paid = g.day.to_numpy(), g.paid.to_numpy()
        rng, un = np.random.default_rng(crc32(ch.encode())), np.flatnonzero(~paid)     # the same draw as v1
        pick = np.sort(np.r_[np.flatnonzero(paid), rng.choice(un, min(len(un), PER_CREATOR), replace=False)])
        asks = {"rows": [(i, day[i] - x - MATURE) for i, x in zip(pick, rng.integers(GAP, GAP + 28, len(pick)))]}
        ip = np.flatnonzero(paid)
        for name, s, e in () if MATURE else (("plans", TEST, LAST), ("plans_tune", TUNE, TEST)):
            asks[name] = [(ip[q], t) for t in weeks(s, e) if (q := np.searchsorted(day[ip], t + GAP)) < len(ip) and day[ip][q] < t + GAP + 28]
        for name, a in asks.items():
            if a and (r := one(ch, g, E[g.index[0]:g.index[-1] + 1], W.get(ch), a)) is not None:
                out[name].append(r)
    for name, r in ((n, r) for n, r in out.items() if r):
        d = pd.concat(r, ignore_index=True)
        d[[*V1, *NEW, "y"]] = d[[*V1, *NEW, "y"]].astype("f4")
        d.to_parquet(OUT / f"{name}{TAG}-{k}.parquet", index=False)
    return k


def build(workers=7):
    with Pool(workers, maxtasksperchild=2) as pool:
        for n, k in enumerate(pool.imap_unordered(part, range(PARTS)), 1):
            print(n, end=" ", flush=True)
    for name in ("rows",) if MATURE else ("rows", "plans", "plans_tune"):
        d = pd.concat([pd.read_parquet(OUT / f"{name}{TAG}-{k}.parquet") for k in range(PARTS)], ignore_index=True)
        d.sort_values(["ch", "cut", "day"], ignore_index=True).to_parquet(OUT / f"{name}{TAG}.parquet", index=False)
        [(OUT / f"{name}{TAG}-{k}.parquet").unlink() for k in range(PARTS)]
        print(name, d.shape)


if __name__ == "__main__":
    for step in sys.argv[1:] or ["partition", "fit_text", "build"]:
        globals()[step]()
