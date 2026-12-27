"""Trend Scout: which topics should beat creators' usual views over the next weeks."""
import re

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from .config import DATA, GAP, TEST
from .features import day_number

TOPICS = {"skincare": r"skin ?care|sunscreen|\bspf\b|acne|serum|moisturi", "makeup": r"make ?up|lipstick|foundation|eyeshadow|palette|contour",
          "hair": r"\bhair", "fashion": r"outfit|fashion|\bstyle\b|clothing|try.on|lookbook|sneaker", "fitness": r"workout|\bgym\b|fitness|\babs\b|exercise|\byoga\b|muscle",
          "food": r"recipe|\bcook|baking|\bbake\b|\beat(?:ing)?\b|\bfood|mukbang|taste", "health": r"diet|weight loss|healthy|keto|vegan|mental health",
          "phones": r"iphone|android|samsung|pixel \d|smartphone|oneplus|xiaomi", "computers": r"laptop|\bpc\b|macbook|keyboard|monitor|graphics card",
          "cameras": r"camera|\blens\b|gopro|drone|vlogging gear", "gaming": r"gameplay|fortnite|minecraft|\bgta\b|roblox|\bgam(?:e|es|ing)\b|playthrough",
          "cars": r"\bcars?\b|engine|\bdrive\b|turbo|truck|motorcycle|\bbike", "travel": r"travel|\btrip\b|hotel|airport|\btour\b|vacation|\bflight",
          "home": r"\bhome\b|\broom\b|decor|clean(?:ing)? with|organi[sz]|furniture", "study": r"stud(?:y|ying|ent)|college|school|exam|university",
          "money": r"\bmoney\b|invest|budget|\bstock|passive income|side hustle|save \$", "parenting": r"\bbaby\b|\bmom\b|pregnan|toddler|newborn",
          "music": r"\bcover\b|guitar|piano|\bsong|\bmusic|\bbeat\b", "diy": r"\bdiy\b|woodwork|\bbuild(?:ing)?\b|\bcraft|how to make",
          "books": r"\bbooks?\b|reading (?:list|vlog)|booktube", "pets": r"\bdogs?\b|\bpupp|\bcats?\b|\bkitten|aquarium"}
AREAS = {"beauty": ["skincare", "makeup", "hair", "fashion"], "wellness": ["fitness", "food", "health"],
         "tech": ["phones", "computers", "cameras", "gaming"], "lifestyle": ["travel", "home", "parenting", "pets", "books", "diy"],
         "student": ["study", "money", "books", "computers", "fashion"]}
_RE = {k: re.compile(v, re.I) for k, v in TOPICS.items()}
WINDOW = 28


def topics_of(title):
    return [k for k, r in _RE.items() if r.search(title)]


def lifts():
    """Each topic-post's result against the creator's previous 20 posts."""
    p = pq.read_table(DATA / "posts.parquet", columns=["ch", "date", "views", "title"]).to_pandas()
    early = set(pd.read_parquet(DATA / "early.parquet").ch)
    from .config import is_locked
    p = p[~p.ch.isin([c for c in p.ch.unique() if is_locked(c, c in early)])]
    p["day"] = p.date.to_numpy().astype("datetime64[D]").astype(int)
    p = p.sort_values(["ch", "day"], kind="stable", ignore_index=True)
    lv = np.log(p.views)
    p["lift"] = (lv - lv.groupby(p.ch).transform(lambda x: x.shift().rolling(20, min_periods=10).median())).clip(-3, 3)
    p["topic"] = p.title.map(topics_of)
    return p.dropna(subset=["lift"]).explode("topic").dropna(subset=["topic"])[["ch", "day", "lift", "topic"]]


def table(x, days):
    """For each topic and planning day: recent, longer and last-year lift, and what happened next (GAP to GAP+28 days on)."""
    out = []
    for topic, g in x.groupby("topic"):
        day, s = g.day.to_numpy(), np.r_[0, np.cumsum(g.sort_values("day").lift.to_numpy())]
        day = np.sort(day)

        def avg(a, b, k=50):       # days a..b-1, small samples pulled to zero
            i, j = np.searchsorted(day, [a, b])
            return (s[j] - s[i]) / (j - i + k), j - i
        for t in days:
            nxt, n = avg(t + GAP, t + GAP + 28, 0) if np.searchsorted(day, t + GAP + 28) > np.searchsorted(day, t + GAP) else (np.nan, 0)
            out.append((topic, t, avg(t - 27, t + 1)[0], avg(t - 90, t + 1)[0], avg(t - 365 + GAP, t - 365 + GAP + 28)[0],
                        avg(t - 730, t + 1)[0], nxt, n))
    return pd.DataFrame(out, columns=["topic", "t", "recent", "quarter", "last_year", "long", "next", "n"])


COLS = ["recent", "quarter", "last_year", "long"]


def fit(tab, before):
    d = tab[(tab.t + GAP + 28 <= before) & (tab.n >= 30)]
    X = d[COLS].to_numpy()
    return np.linalg.solve(X.T @ (X * d.n.to_numpy()[:, None]) + 50 * np.eye(len(COLS)), X.T @ (d.next * d.n).to_numpy())


def main():
    start, end = day_number(TEST), int(pd.Timestamp("2019-07-01").to_datetime64().astype("datetime64[D]").astype(int))
    tab = table(lifts(), range(day_number(TEST) - 7 * 100, end, 7))
    beta = fit(tab, start)
    te = tab[(tab.t >= start) & (tab.n >= 30)].copy()
    te["ours"] = te[COLS].to_numpy() @ beta
    for name, f in (("ours", te.ours), ("same as last 4 weeks", te.recent), ("long-run average", te.long), ("no trend", 0 * te.ours)):
        r = f.corr(te.next) if f.std() else 0
        print(f"{name:22s} error {np.average((f - te.next).abs(), weights=te.n):.4f}  correlation {r:.2f}")
    # does it know more than each topic's long-run level?
    a, b = te.ours - te.long, te.next - te.long
    print(f"beyond long-run level: correlation {a.corr(b):.2f}; topics {te.topic.nunique()} weeks {te.t.nunique()} weights {beta.round(2)}")
    tab.assign(ours=tab[COLS].to_numpy() @ beta).to_parquet(DATA / "trends.parquet", index=False)


if __name__ == "__main__":
    main()
