"""Does the new planner keep its promises for any product and budget? Every product type we know, four budgets, every planning week, real results.
Usage: python -m v2.universal [2018|2019]"""
import json
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

from app import brief, roster
from app.market import screen
from app.planner import _pick
from pipeline.evaluate import PRICES
from .final import blocks
from .score import DATA, T1

BUDGETS = (50_000, 1_000_000, 5_000_000, 20_000_000)
RULES = {"price follows usual views": PRICES["price follows usual views"], "price follows followers": PRICES["price follows followers"]}
CAP = 20          # results count up to 20 times usual views, as in every other test
W = K = None


def load_weeks(year):
    o, z = pd.read_parquet(DATA / "v2/market.parquet"), np.load(DATA / "v2/pictures.npz")
    o = o[(o.cut >= T1) == (year == "2019")]
    return {int(t): (g, z["prof"][g.index], z["vec"][g.index]) for t, g in o.groupby("cut")}


def _week(t):
    g, prof, vec = W[t]
    out = []
    real = np.minimum(g[["real", "real2", "real3", "real4"]].to_numpy(), CAP * g.usual.to_numpy()[:, None])
    for r in (2, 3):          # a repeat we cannot see is taken as that creator's average ad
        real[:, r - 1] = np.where(np.isnan(real[:, r - 1]), np.nanmean(real[:, :r - 1], 1), real[:, r - 1])
    real[:, 3] = np.where(np.isnan(real[:, 3]), real[:, :3].mean(1), real[:, 3])
    subs = g.subs.to_numpy()
    for rule, f in RULES.items():
        w = {"id": np.arange(len(g)), "usual": g.usual.to_numpy(), "mid": g.mid.to_numpy(), "sigma": g.sigma.to_numpy(), "age": g.age.to_numpy(), "teen": g.teen_risk.to_numpy(), "flag": g.flag.map({"": 0, "org": 1, "risk": 2}).to_numpy(),
             "prof": prof, "vecs": vec, "price": np.maximum(2000, f(subs, g.usual.to_numpy()))}
        for name, rx, want, avoid, group in brief.PRODUCTS:
            b = {"want": want, "avoid": (set(avoid) | brief.BLOCKED) - set(want), "vec": None, "group": group}
            keep, _ = screen(b, w)
            fit = brief.fit(b, prof, vec)[0]
            for B in BUDGETS:
                p = roster.plan(keep, B, K, sims=500) if keep else {"lines": []}
                if not p["lines"]:
                    continue
                got = np.array([real[x["row"], :x["posts"]].sum() for x in p["lines"]])
                q = np.array([x["fit"] for x in p["lines"]])
                rival, left = [], p["spent"]          # same money, same suitable creators, most followers first
                for x in sorted(keep, key=lambda x: -subs[x["row"]]):
                    if x["price"] <= left:
                        rival.append(x)
                        left -= x["price"]
                raw = _pick([dict(usual=w["usual"][i], mid=w["mid"][i], mean=w["mid"][i] + .5 * w["sigma"][i] ** 2, price=w["price"][i], i=i) for i in range(len(g))], B, 10) if B == 1_000_000 else []
                out.append(dict(week=t, rule=rule, product=name, budget=B, creators=len(q), posts=sum(x["posts"] for x in p["lines"]), used=p["spent"] / B, suitable=len(keep), floor=p["floor"], mid=p["mid"], got=got.sum(), fit=p["qualified"],
                                qualified=(got * q).sum(), rival=sum(real[x["row"], 0] * x["fit"] for x in rival),
                                raw_fit=np.average(fit[[x["i"] for x in raw]], weights=[x["price"] for x in raw]) if raw else np.nan))
    return out


def main(year="2018"):
    global W, K
    W, K = load_weeks(year), pd.read_pickle(DATA / "v2/lean.pkl").plan_
    with get_context("fork").Pool(8) as pool:
        r = pd.DataFrame([x for q in pool.imap_unordered(_week, W) for x in q]).sort_values("week", ignore_index=True)
    r["bias"] = r.got / r.mid
    f = lambda g: pd.Series(dict(plans=len(g), creators=g.creators.median(), posts=g.posts.median(), most=g.creators.max(), used=g.used.mean(), floor=(g.got >= g.floor).mean(), bias=g.bias.median() - 1, total=g.got.sum() / g.mid.sum() - 1, fit=g.fit.mean(), raw_fit=g.raw_fit.mean()))
    pd.set_option("display.width", 220, "display.max_columns", 20)
    print(year, "\n", r.groupby("budget").apply(f).round(3), "\n", r.groupby("rule").apply(f).round(3), "\n", r.groupby(["product"]).apply(f).round(3))
    g = r[r.creators >= 4]
    v = blocks(g.week, np.log(g.qualified / g.rival))
    say = {"plans": len(r), "floor held": blocks(r.week, r.got >= r.floor), "floor held, 4+ creators": blocks(g.week, g.got >= g.floor), "median bias": float(r.bias.median() - 1), "all added up": float(r.got.sum() / r.mid.sum() - 1),
           "qualified views vs most followed, same suitable creators": [float(np.exp(x)) for x in v], "average fit": float(r.fit.mean()), "fit when raw views alone decide (₹10 lakh)": float(r.raw_fit.mean()),
           "by budget": {str(k): {a: round(float(b), 3) for a, b in f(x).items()} for k, x in r.groupby("budget")}}
    (DATA.parent / f"results/v2_universal_{year}.json").write_text(json.dumps(say, indent=1, ensure_ascii=False))
    print({k: v for k, v in say.items() if k != "by budget"})


if __name__ == "__main__":
    main(*sys.argv[1:])
