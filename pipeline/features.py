"""One row per post, using only what a manager could know GAP days before it went live."""
import re
from datetime import date
from multiprocessing import Pool
from zlib import crc32

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from .config import DATA, GAP, LAST, TEST, TUNE, is_locked

FORMATS = {"tutorial": r"how to|tutorial|\bdiy\b|guide|tips|learn|routine",
           "review": r"review|unbox|haul|first impression|\bvs\b|\btest(?:ed|ing)?\b|\btry(?:ing)?\b",
           "vlog": r"vlog|day in|week in|my life|q&a|story ?time|travel|\btrip\b",
           "challenge": r"challenge|prank|giveaway|\bvs\.",
           "list": r"\btop \d|\b\d+ (?:best|things|ways|tips|reasons)"}
_FMT = {k: re.compile(v, re.I) for k, v in FORMATS.items()}
KINDS = [*FORMATS, "other"]
EPOCH = date(1970, 1, 1)
PER_CREATOR = 60   # unpaid posts kept per creator, so prolific creators do not dominate
MIN_PAST = 10
CLIP = 3.0


def kind(title: str) -> int:
    return next((i for i, r in enumerate(_FMT.values()) if r.search(title)), len(_FMT))


FEATURES = ["base", "last", "last3", "last5", "spread", "drift", "top", "low", "days_since", "days_for_10", "ahead",
            "month", "cat", "kind", "paid", "kind_lift", "kind_n", "paid_lift", "paid_n",
            "half_life", "long", "gap_days", "known", "ad_load", "ads_since", "ad_last", "ad_half_life", "ad_gap", "weekday", "kind_share",
            "subs", "subs_4w", "subs_12w", "watch", "watch_trend", "base_per_sub"]


def _weekly(w, day):
    """Audience on `day`: size, growth, and weekly views per follower (who is still watching)."""
    nan = [np.nan] * 5
    if w is None:
        return nan
    wk, subs, views = w
    j = np.searchsorted(wk, day, side="right") - 1
    if j < 13 or day - wk[j] > 21 or subs[j] <= 0:
        return nan
    gain4 = max(views[j] - views[j - 4], 0) / 4
    gain12 = max(views[j] - views[j - 12], 0) / 12
    grow = lambda k: np.log(subs[j] / subs[j - k]) if subs[j - k] > 0 else np.nan
    return [np.log(subs[j]), grow(4), grow(12), np.log((gain4 + 1) / subs[j]), np.log((gain4 + 1) / (gain12 + 1))]


def creator_rows(day, views, paid, cat, kinds, weekly, asks=None):
    """Arrays must be sorted by day. `asks` = [(post index, planning day)]: nothing after the planning day is used.
    Returns [(post index, planning day, features, y)]."""
    lv = np.log(views)
    lift = np.full(len(day), np.nan)
    for i, j in enumerate(np.searchsorted(day, day - GAP, side="right")):
        if j >= MIN_PAST:
            lift[i] = np.clip(lv[i] - np.median(lv[max(0, j - 20):j]), -CLIP, CLIP)
    out = []
    for i, cut in asks if asks is not None else [(i, day[i] - GAP) for i in range(len(day))]:
        j = np.searchsorted(day, cut, side="right")       # posts[:j] are known
        if j < MIN_PAST:
            continue
        h = lv[max(0, j - 20):j]
        base = np.median(h)
        known = lift[:j]
        ok = ~np.isnan(known)
        same, ads = known[ok & (kinds[:j] == kinds[i])][-30:], known[ok & paid[:j]][-10:]
        wk = _weekly(weekly, cut)
        w = .5 ** (np.arange(len(h))[::-1] / 4)
        in20 = paid[max(0, j - 20):j]
        recent_ads = np.flatnonzero(in20)
        ad_views = lv[:j][paid[:j]][-8:] - base                  # recent ads against what is usual now
        aw = .5 ** (np.arange(len(ad_views))[::-1] / 2)
        out.append((i, cut, [base, h[-1] - base, h[-3:].mean() - base, h[-5:].mean() - base, h.std(),
                             h[-10:].mean() - (h[:-10].mean() if len(h) > 10 else h.mean()),
                             np.quantile(h, .9) - base, np.quantile(h, .1) - base,
                             cut - day[j - 1], day[j - 1] - day[j - MIN_PAST], day[i] - cut,
                             pd.Timestamp(day[i], unit="D").month, cat[i], kinds[i], paid[i],
                             same.sum() / (len(same) + 4), len(same), ads.sum() / (len(ads) + 2), len(ads),
                             (w * h).sum() / w.sum() - base, np.median(lv[max(0, j - 80):j]) - base,
                             (day[j - 1] - day[max(0, j - 20)]) / min(j, 20), min(j, 500), len(recent_ads) / len(h),
                             len(h) - recent_ads[-1] if len(recent_ads) else 99,
                             ad_views[-1] if len(ad_views) else np.nan, (aw * ad_views).sum() / (aw.sum() + .5) if len(ad_views) else np.nan,
                             np.median(h[in20]) - np.median(h[~in20]) if in20.any() and not in20.all() else np.nan, (day[i] + 4) % 7, (kinds[max(0, j - 20):j] == kinds[i]).mean(),
                             *wk, base - wk[0]], lv[i] - base))
    return out


def frame(ch, p, w, asks):
    day = p["day"].to_numpy()
    r = creator_rows(day, p["views"].to_numpy(), p["paid"].to_numpy(), p["cat"].to_numpy(), p["kind"].to_numpy(), w, asks)
    if not r:
        return None
    d = pd.DataFrame(np.array([x for *_, x, _ in r], float), columns=FEATURES)
    return d.assign(y=[x[3] for x in r], day=day[[x[0] for x in r]], cut=[x[1] for x in r], ch=ch)


def _one(args):
    """Posts to learn from, each planned a random 2 to 6 weeks ahead."""
    ch, p, w = args
    day, paid = p["day"].to_numpy(), p["paid"].to_numpy()
    rng = np.random.default_rng(crc32(ch.encode()))
    un = np.flatnonzero(~paid)
    pick = np.sort(np.r_[np.flatnonzero(paid), rng.choice(un, min(len(un), PER_CREATOR), replace=False)])
    return frame(ch, p, w, [(i, day[i] - g) for i, g in zip(pick, rng.integers(GAP, GAP + 28, len(pick)))])


def _dates(args):
    """For each planning date: the creator's first paid post going live 2 to 6 weeks later."""
    ch, p, w, dates = args
    ads = np.flatnonzero(p["paid"].to_numpy())
    day = p["day"].to_numpy()[ads]
    asks = []
    for t in dates:
        k = np.searchsorted(day, t + GAP)
        if k < len(day) and day[k] < t + GAP + 28:
            asks.append((ads[k], t))
    return frame(ch, p, w, asks) if asks else None


def day_number(x):
    return (x - EPOCH).days


def load():
    """(posts per creator, weekly history per creator), ready for the functions above."""
    p = pq.read_table(DATA / "posts.parquet").to_pandas()
    p["day"] = p.date.to_numpy().astype("datetime64[D]").astype(int)
    p["kind"] = p.title.map(kind)
    cats = sorted(p["cat"].unique())
    pd.Series(cats, name="cat").to_frame().to_parquet(DATA / "cats.parquet")
    p["cat"] = p["cat"].map({c: i for i, c in enumerate(cats)})
    p = p.sort_values(["ch", "day"], kind="stable")
    w = pd.read_parquet(DATA / "weekly.parquet").dropna()
    w["day"] = w.week.to_numpy().astype("datetime64[D]").astype(int)
    W = {c: (g.day.to_numpy(), g.subs.to_numpy(), g.views.to_numpy()) for c, g in w.groupby("ch")}
    return {c: g[["day", "views", "paid", "cat", "kind"]] for c, g in p.groupby("ch")}, W


def _run(fn, jobs, workers):
    early = set(pd.read_parquet(DATA / "early.parquet").ch)
    with Pool(workers) as pool:
        d = pd.concat([x for x in pool.imap_unordered(fn, jobs, chunksize=32) if x is not None], ignore_index=True)
    d["locked"] = d.ch.map({c: is_locked(c, c in early) for c in d.ch.unique()})
    return d.sort_values(["ch", "cut", "day"], ignore_index=True)


def build(workers=8):
    P, W = load()
    _run(_one, ((c, p, W.get(c)) for c, p in P.items()), workers).to_parquet(DATA / "rows.parquet", index=False)
    plan_rows(P, W, TEST, LAST, "plans.parquet", workers)
    plan_rows(P, W, TUNE, TEST, "plans_tune.parquet", workers)   # 2018 campaigns, for choices made before testing


def plan_rows(P, W, start, end, name, workers=8):
    """Weekly planning dates whose posts are all live before `end`."""
    dates = list(range(day_number(start), day_number(end) - GAP - 28 + 2, 7))
    _run(_dates, ((c, p, W.get(c), dates) for c, p in P.items()), workers).to_parquet(DATA / name, index=False)


def split(d):
    n, free = day_number, ~d.locked
    return {"train": d[free & (d.day < n(TUNE))], "tune": d[free & (d.cut >= n(TUNE)) & (d.day < n(TEST))],
            "test": d[free & (d.cut >= n(TEST))], "locked": d[d.locked & (d.cut >= n(TEST))]}


if __name__ == "__main__":
    build()
    d = pd.read_parquet(DATA / "rows.parquet")
    for k, v in split(d).items():
        print(f"{k:7s} posts {len(v):>9,} paid {int(v.paid.sum()):>7,} creators {v.ch.nunique():>6,}")
    print(f"weekly history for {d.subs.notna().mean():.0%} of rows; plan rows {len(pd.read_parquet(DATA / 'plans.parquet')):,}")
