"""Simulated ₹10,00,000 campaigns. v1 and v2 face the same pools, prices and real outcomes. v2's settings are learned on 2018 campaigns, then 2019 is run."""
import json, sys
from multiprocessing import get_context
import numpy as np, pandas as pd
from app.planner import plan as plan_v1
from pipeline.evaluate import BUDGET, PRICES, interval
from .planner import plan as plan_v2
from .score import *

RULES = list(PRICES)

def pools(d, f):
    """f = columns to add: mid, sigma, and v1's mean and width. One pool per planning week and channel category with 25+ creators."""
    d = pd.concat([d[["ch", "cut", "cat_h", "base", "subs", "last5", "y"]].reset_index(drop=True), f.reset_index(drop=True)], axis=1)
    d = d[d.subs.notna()].astype({c: "f8" for c in ("base", "subs", "last5", "y")})
    d["usual"], d["real"] = np.exp(d.base), np.exp(d.base + np.minimum(d.y, np.log(20)))
    return [(t, c, g.rename(columns={"ch": "id"}).drop(columns=["cut", "cat_h"])) for (t, c), g in d.groupby(["cut", "cat_h"]) if len(g) >= 25]

def _one(a):
    (t, cat, g), how, k = a; out = []
    for rule in RULES:
        c = g.assign(price=np.maximum(2000, PRICES[rule](np.exp(g.subs), g.usual))).to_dict("records"); real = {x["id"]: x["real"] for x in c}
        if how == "v1":
            p = plan_v1(c, BUDGET, k); r = dict(ids=p.ids, spent=p.spent, floor=p.floor, mid=p.mid, high=p.high)
        else: r = plan_v2(c, BUDGET, k, sims=k.get("sims", 2000))
        got = sum(real[i] for i in r.pop("ids")); out.append(r | dict(got=got, rule=rule, week=t, cat=cat))
    return out

def run(pool, P, how, k):
    return pd.DataFrame([r for rs in pool.imap(_one, [(p, how, k) for p in P], chunksize=6) for r in rs])

def summary(r):
    f = lambda g: dict(bias=float(np.median(g.got / g.mid) - 1), total=float(g.got.sum() / g.mid.sum() - 1), floor=float((g.got >= g.floor).mean()), promise=float((g.floor / g.spent).mean() * 1e6), got=float(np.exp(np.log(g.got).mean())), in80=float(((g.got >= g.get("low", g.floor)) & (g.got <= g.high)).mean()), n=len(g))
    return {k: f(g) for k, g in r.groupby("rule")} | {"all": f(r)}

def misses(d, mid, sigma):
    """What H2 2018 ads looked like around the forecast: individual misses, and the part shared by a week and category."""
    w = cw(d); e = np.clip((d.y.to_numpy() - mid) / sigma, -4, 4)
    g = pd.DataFrame({"e": e, "w": w, "k": ((d.cut.to_numpy() - T0) // 28) * 100 + d.cat_h.to_numpy()}).groupby("k")
    n, m, v = g.w.apply(lambda x: x.sum() ** 2 / (x * x).sum()), g.apply(lambda x: np.average(x.e, weights=x.w)), g.e.var()
    ok = n >= 15; n, m, v = n[ok], m[ok], v[ok]; c = np.average(m, weights=n)
    real = max(np.average((m - c) ** 2, weights=n) - np.average(v / n, weights=n), 0); seen = np.average((m - c) ** 2, weights=n)
    print(f"shared week-and-category swing: {real**.5:.3f} of a creator's own range, from {ok.sum()} blocks")
    return dict(miss=e - np.average(e, weights=w), miss_w=w / w.sum(), shock=((m - c) * (real / seen) ** .5).to_numpy(), shock_w=(n / n.sum()).to_numpy())
