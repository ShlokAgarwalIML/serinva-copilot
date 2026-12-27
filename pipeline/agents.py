"""Test 8: what does each agent add? Usage: python -m pipeline.agents [test|locked]"""
import json
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from app.audience import signs, suit
from app.planner import moved, plan

from .audit import audit
from .config import DATA, ROOT, TEST
from .evaluate import BUDGET, PRICES, candidates, interval, per_creator
from .features import day_number, split
from .trends import AREAS, COLS, fit, topics_of

TREND_WEIGHT = .35      # learned on July-December 2018 paid posts: how much of a topic's forecast lift carries over


def trend_lift(d):
    """Trend Scout's lift for each planned post, from the topic of the brief. Never negative; 0 when no topic is known."""
    tab = pd.read_parquet(DATA / "trends.parquet")
    f = tab.assign(f=tab[COLS].to_numpy() @ fit(tab, day_number(TEST)))
    f["f"] -= f.groupby("t").f.transform("mean")          # above the average topic that week
    look = f.set_index(["topic", "t"]).f.to_dict()
    ads = pq.read_table(DATA / "posts.parquet", columns=["ch", "date", "title"],
                        filters=[("paid", "=", True), ("ch", "in", d.ch.unique().tolist())]).to_pandas()
    ads["day"] = ads.date.to_numpy().astype("datetime64[D]").astype(int)
    title = ads.drop_duplicates(["ch", "day"]).set_index(["ch", "day"]).title.to_dict()
    first = tab.t.min()
    out = []
    for ch, day, cut in zip(d.ch, d.day, d.cut):
        got = [look.get((k, first + (cut - first) // 7 * 7)) for k in topics_of(title.get((ch, day), ""))]
        got = [x for x in got if x is not None]
        out.append(max(0.0, TREND_WEIGHT * float(np.mean(got))) if got else 0.0)
    return np.array(out)


def topic_choice():
    """Trend Scout's main job: what the video should be about. Lift of its top topic over the average topic in each area, 2019."""
    tab = pd.read_parquet(DATA / "trends.parquet")
    t = tab[(tab.t >= day_number(TEST)) & (tab.n >= 30)].assign(f=lambda x: x[COLS].to_numpy() @ fit(tab, day_number(TEST)))
    out = {}
    for area, topics in AREAS.items():
        g = [x for _, x in t[t.topic.isin(topics)].groupby("t") if len(x) >= 3]
        pick = lambda col: np.array([x.next[x[col].idxmax()] - x.next.mean() for x in g])
        out[area] = {"weeks": len(g), "ours vs average topic": round(float(np.exp(pick("f").mean())), 3),
                     "always-best topic vs average": round(float(np.exp(pick("long").mean())), 3)}
    return out


def _campaign(args):
    t, cat, g, pred, noise = args
    rows = []
    for rule, f in PRICES.items():
        c = candidates(g, pred, f)
        for x, lift, s in zip(c, g.trend, g.signs):
            x["trend"], x["signs"] = lift, s
        real = {x["id"]: x["real"] for x in c}
        views = lambda p: sum(real[i] for i in p.ids)
        flat = [x | {"trend": 0.0} for x in c]
        full, no_trend = plan(c, BUDGET, noise), plan(flat, BUDGET, noise)
        no_intel = plan([x | {"mean": 0.0, "mid": 0.0} for x in flat], BUDGET, noise)
        safe, _ = suit(c, "adults_only")
        adults = plan(safe, BUDGET, noise)
        young = lambda p: sum("young" in x["signs"]["found"] for x in c if x["id"] in p.ids) / max(len(p.ids), 1)
        rows.append({"week": t, "cat": cat, "rule": rule, "full": views(full), "no trend": views(no_trend), "no intel": views(no_intel),
                     "trend moved": moved(full, no_trend), "intel moved": moved(no_trend, no_intel),
                     "audience moved": moved(full, adults), "adults": views(adults), "young before": young(full), "young after": young(adults)})
    return rows


def main(part="test"):
    m = pd.read_pickle(DATA / "model.pkl")
    d = pd.read_parquet(DATA / "plans.parquet")
    d = d[(d.locked == (part == "locked")) & d.subs.notna()].reset_index(drop=True)
    d["trend"] = trend_lift(d)
    t = pq.read_table(DATA / "posts.parquet", columns=["ch", "date", "title", "cat"], filters=[("ch", "in", d.ch.unique().tolist())]).to_pandas()
    t = t[t.date < TEST].groupby("ch").tail(100)          # titles known before every planning date
    look = {c: signs(g.title.tolist(), g["cat"].iloc[-1]) for c, g in t.groupby("ch")}
    d["signs"] = [look.get(c, signs([])) for c in d.ch]
    pred = m.predict(d)
    jobs = [(k[0], k[1], g, pred.loc[g.index], m.noise_) for k, g in d.groupby(["cut", "cat"]) if len(g) >= 25]
    with Pool(8) as pool:
        r = pd.DataFrame([x for q in pool.imap(_campaign, jobs, chunksize=4) for x in q])
    block = (r.week - r.week.min()) // 42
    out = {"campaigns": len(jobs)}
    for a, b, k in (("no intel", "no trend", "Influencer Intel"), ("no trend", "full", "Trend Scout")):
        gain = np.log(r[b] / r[a])
        out[k] = {"views with vs without": [round(float(np.exp(gain.mean())), 4), *(round(float(np.exp(v)), 4) for v in interval(np.mean, gain.groupby(block).mean().to_numpy()))],
                  "plans changed": round(float((r["intel moved" if k == "Influencer Intel" else "trend moved"] > 0).mean()), 3),
                  "won, lost": [round(float((gain > 1e-9).mean()), 3), round(float((gain < -1e-9).mean()), 3)]}
    out["Trend Scout, choosing the topic"] = topic_choice()
    out["Auditor, adults-only product"] = {
        "plans changed": round(float((r["audience moved"] > 0).mean()), 3), "share of picks with a young audience, before": round(float(r["young before"].mean()), 3),
        "after": round(float(r["young after"].mean()), 3), "views kept": round(float(r.adults.sum() / r.full.sum()), 3)}
    w = pd.read_parquet(DATA / "weekly.parquet").dropna()
    w["day"] = w.week.to_numpy().astype("datetime64[D]").astype(int)
    W = {c: (g.day.to_numpy(), g.subs.to_numpy(), g.views.to_numpy()) for c, g in w[w.ch.isin(set(d.ch))].groupby("ch")}
    s = split(pd.read_parquet(DATA / "rows.parquet"))[part]
    s = s[s.paid > 0]
    flag = np.array([audit(W.get(c), x)["flag"] for c, x in zip(s.ch, s.cut)])
    miss = s.y - m.predict(s).mid
    out["Auditor, odd follower jumps"] = {"posts flagged": round(float(flag.mean()), 4), "average miss, flagged": round(float(per_creator(s[flag], miss[flag]).mean()), 3),
                                          "average miss, others": round(float(per_creator(s[~flag], miss[~flag]).mean()), 3)}
    (ROOT / "results" / f"agents_{part}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
