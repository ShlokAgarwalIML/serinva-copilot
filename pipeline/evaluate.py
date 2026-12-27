"""Tests 1, 3, 4, 5 and 6 of the design. Run pipeline.model first.
Usage: python -m pipeline.evaluate [test|locked]"""
import json
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

from app.planner import plan

from .config import DATA, ROOT
from .features import split

BUDGET = 1_000_000
PRICES = {   # rupees per post, all simulated
    "price follows usual views": lambda subs, usual: .5 * usual,
    "price follows followers": lambda subs, usual: .05 * subs,
    "big names discounted": lambda subs, usual: 12 * subs ** .6,
    "big names at a premium": lambda subs, usual: .004 * subs ** 1.2}
RNG = np.random.default_rng(7)


def per_creator(d, x):
    return pd.Series(np.asarray(x, float), index=d.index).groupby(d.ch).mean().to_numpy()


def interval(fn, *cols, n=3000):
    """95% interval by resampling whole creators (or whole blocks of plans)."""
    k = len(cols[0])
    b = [fn(*(c[i] for c in cols)) for i in (RNG.integers(0, k, k) for _ in range(n))]
    return [round(float(q), 4) for q in np.quantile(b, [.025, .975])]


def forecasts(m, d):
    """Tests 1 and 3, on paid posts, every creator counting equally."""
    d = d[d.paid > 0]
    p = m.predict(d)
    own_ads = d.paid_lift * (d.paid_n + 2) / d.paid_n.clip(lower=1)
    ours = per_creator(d, (d.y - p.mid).abs())
    out = {"paid_posts": len(d), "creators": int(d.ch.nunique())}
    for name, guess in (("usual views", 0 * d.y), ("average of last 5", d.last5), ("own past ads", own_ads)):
        theirs = per_creator(d, (d.y - guess).abs())
        cut = lambda a, b: 1 - a.mean() / b.mean()
        out[f"error cut vs {name}"] = [round(float(cut(ours, theirs)), 4), *interval(cut, ours, theirs)]
    held = per_creator(d, (d.y >= p.lo) & (d.y <= p.hi))
    out["80% range held"] = [round(float(held.mean()), 4), *interval(np.mean, held)]
    out["typical range, times usual"] = [round(float(np.exp(np.median(v))), 2) for v in (p.lo, p.hi)]
    return out


def candidates(d, p, price):
    d = d.assign(usual=np.exp(d.base), mid=p.mid, mean=p["mean"], width=(p.hi - p.lo) / 2, real=np.exp(d.base + np.minimum(d.y, np.log(20))),
                 price=np.maximum(2000, price(np.exp(d.subs), np.exp(d.base))))
    return d[["ch", "usual", "mid", "mean", "width", "price", "real", "last5", "subs"]].rename(columns={"ch": "id"}).to_dict("records")


def most_followed(c):
    out, left = [], BUDGET
    for x in sorted(c, key=lambda x: -x["subs"]):
        if len(out) < 10 and x["price"] <= left:
            out.append(x["id"])
            left -= x["price"]
    return out


def _campaign(args):
    t, cat, g, pred, noise = args
    rows = []
    for rule, f in PRICES.items():
        c = candidates(g, pred, f)
        real = {x["id"]: x["real"] for x in c}
        ours = plan(c, BUDGET, noise)
        usual = plan([x | {"mean": 0.0, "mid": 0.0} for x in c], BUDGET, noise).ids
        hot = plan([x | {"mean": x["last5"], "mid": x["last5"]} for x in c], BUDGET, noise).ids
        got = {"ours": ours.ids, "most followed": most_followed(c), "usual views": usual, "hot lately": hot}
        got = {k: sum(real[i] for i in v) for k, v in got.items()}
        rows.append(got | {"rule": rule, "week": t, "cat": cat, "pool": len(c), "floor": ours.floor, "mid": ours.mid,
                           "high": ours.high, "naive": sum(x["usual"] for x in c if x["id"] in usual)})
    return rows


def campaigns(m, d, workers=8):
    """One simulated campaign per planning week and category with at least 25 creators to choose from."""
    d = d[d.subs.notna()]
    pred = m.predict(d)
    jobs = [(t, cat, g, pred.loc[g.index], m.noise_) for (t, cat), g in d.groupby(["cut", "cat"]) if len(g) >= 25]
    with Pool(workers) as pool:
        return pd.DataFrame([r for rs in pool.imap(_campaign, jobs, chunksize=4) for r in rs])


def plan_scores(r):
    out = {}
    first = r.week.min()
    for rule, g in r.groupby("rule"):
        # weeks overlap and campaigns share creators, so whole 6-week blocks are resampled
        block = ((g.week - first) // 42).to_numpy()
        keys = np.unique(block)
        o = {"campaigns": len(g), "categories": int(g["cat"].nunique()), "independent blocks": len(keys)}
        for k in ("most followed", "usual views", "hot lately"):
            gain = np.log(g.ours.to_numpy() / g[k].to_numpy())
            means = np.array([gain[block == b].mean() for b in keys])
            o[f"views vs {k}"] = [round(float(np.exp(gain.mean())), 3), *(round(float(np.exp(v)), 3) for v in interval(np.mean, means))]
            o[f"won, lost vs {k}"] = [round(float((gain > 1e-9).mean()), 3), round(float((gain < -1e-9).mean()), 3)]
            o[f"blocks vs {k}"] = [round(float(np.exp(v)), 3) for v in means]
        o["floor reached"] = round(float((g.ours >= g.floor).mean()), 3)
        o["inside range"] = round(float(((g.ours >= g.floor) & (g.ours <= g.high)).mean()), 3)
        o["floor / middle"] = round(float((g.floor / g.mid).median()), 3)
        o["usual-views plan fell short"] = round(float((g["usual views"] < g.naive).mean()), 3)
        o["real / our middle"] = round(float((g.ours / g.mid).median()), 3)
        out[rule] = o
    return out


def main(part="test"):
    s = split(pd.read_parquet(DATA / "rows.parquet"))
    path = DATA / "model.pkl"
    m = pd.read_pickle(path)
    pl = pd.read_parquet(DATA / "plans.parquet")
    r = campaigns(m, pl[pl.locked == (part == "locked")].reset_index(drop=True))
    out = {"rows": {k: len(v) for k, v in s.items()}, "forecasts": forecasts(m, s[part]), "plans": plan_scores(r)}
    dest = ROOT / "results" if DATA == ROOT / "data" else DATA
    dest.mkdir(exist_ok=True)
    (dest / f"{part}.json").write_text(json.dumps(out, indent=1))
    r.to_parquet(DATA / f"campaigns_{part}.parquet", index=False)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
