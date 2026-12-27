"""Test 8 on Lean v2: what each agent adds. Same campaigns, prices and agents as v1's test; only the forecasts and the simulation are Lean v2's.
Usage: python -m v2.agents [open|locked]"""
import json
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from app.audience import signs, suit
from pipeline.agents import topic_choice, trend_lift
from pipeline.audit import audit
from pipeline.config import TEST
from pipeline.evaluate import BUDGET, PRICES
from .final import blocks
from .planner import plan
from .score import DATA, T1, cw, load


def _campaign(a):
    (t, cat, g), k = a
    rows = []
    for rule, f in PRICES.items():
        c = g.assign(price=np.maximum(2000, f(np.exp(g.subs), g.usual))).to_dict("records")
        real, price = {x["id"]: x["real"] for x in c}, {x["id"]: x["price"] for x in c}
        flat = [x | {"trend": 0.} for x in c]
        blind = [x | {"mid": 0., "sigma": 1.} for x in flat]        # no forecast: every creator equal but for usual views
        P = {n: plan(x, BUDGET, k, sims=50)["ids"] for n, x in (("full", c), ("no trend", flat), ("no intel", blind), ("adults", [x for x in suit(c, "adults_only")[0] if x["price"] <= x.get("cap", 1.) * BUDGET]))}
        moved = lambda x, y: P[x] != P[y]
        views = {n: sum(real[i] for i in ids) for n, ids in P.items()}
        young = lambda n: sum("young" in x["signs"]["found"] for x in c if x["id"] in P[n]) / len(P[n])
        rows.append(views | {"week": t, "trend moved": moved("full", "no trend"), "intel moved": moved("no trend", "no intel"),
                             "audience moved": moved("full", "adults"), "young before": young("full"), "young after": young("adults")})
    return rows


def main(which="open"):
    m, d = pd.read_pickle(DATA / "v2/lean.pkl"), load("plans", which)
    d = d[d.subs.notna()].reset_index(drop=True)
    p = m.predict(d)
    t = pq.read_table(DATA / "posts.parquet", columns=["ch", "date", "title", "cat"], filters=[("ch", "in", d.ch.unique().tolist())]).to_pandas()
    look = {c: signs(g.title.tolist(), g["cat"].iloc[-1]) for c, g in t[t.date < TEST].groupby("ch").tail(100).groupby("ch")}
    f = pd.DataFrame(dict(id=d.ch, cut=d.cut, cat=d.cat_h, subs=d.subs, usual=np.exp(d.base.astype(float)), mid=p.mid, sigma=p.sigma, trend=trend_lift(d),
                          signs=[look.get(c, signs([])) for c in d.ch], real=np.exp(d.base.astype(float) + np.minimum(d.y, np.log(20)))))
    jobs = [((*k, g), m.plan_) for k, g in f.groupby(["cut", "cat"]) if len(g) >= 25]
    with get_context("fork").Pool(8) as pool:
        r = pd.DataFrame([x for q in pool.imap(_campaign, jobs, chunksize=4) for x in q])
    out = {"campaigns": len(jobs)}
    for a, b, k, mv in (("no intel", "no trend", "Influencer Intel", "intel moved"), ("no trend", "full", "Trend Scout", "trend moved")):
        g = np.log(r[b] / r[a])
        out[k] = {"views with vs without": [round(float(np.exp(v)), 4) for v in blocks(r.week, g)], "plans changed": round(float(r[mv].mean()), 3),
                  "won, lost": [round(float((g > 1e-9).mean()), 3), round(float((g < -1e-9).mean()), 3)]}
    out["Trend Scout, choosing the topic"] = topic_choice()
    out["Auditor, adults-only product"] = {"plans changed": round(float(r["audience moved"].mean()), 3), "share of picks with a young audience, before": round(float(r["young before"].mean()), 3),
                                           "after": round(float(r["young after"].mean()), 3), "views kept": round(float(r.adults.sum() / r.full.sum()), 3)}
    s = load("rows", which)
    s = s[(s.paid > 0) & (s.cut >= T1)]
    w = pd.read_parquet(DATA / "weekly.parquet", filters=[("ch", "in", s.ch.unique().tolist())]).dropna()
    w["day"] = w.week.to_numpy().astype("datetime64[D]").astype(int)
    W = {c: (g.day.to_numpy(), g.subs.to_numpy(), g["views"].to_numpy()) for c, g in w.groupby("ch")}
    flag = np.array([audit(W.get(c), x)["flag"] for c, x in zip(s.ch, s.cut)])
    miss = (s.y - m.predict(s).mid).to_numpy()
    out["Auditor, odd follower jumps"] = {"posts flagged": int(flag.sum()), "average miss, flagged": round(float(np.average(miss[flag], weights=cw(s[flag]))), 3) if flag.any() else None,
                                          "average miss, others": round(float(np.average(miss[~flag], weights=cw(s[~flag]))), 3)}
    (DATA.parent / f"results/v2_agents_{which}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


if __name__ == "__main__":
    main(*sys.argv[1:])
