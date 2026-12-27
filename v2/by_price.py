"""How much the forecasts add to planning on usual views alone, under each price rule. Open creators only; nothing is trained or tuned.
v2/agents.py gives the average over the four rules, which hides that most of the gain comes from one of them.
Usage: python -m v2.by_price"""
import json
from multiprocessing import get_context

import numpy as np
import pandas as pd

from pipeline.evaluate import BUDGET, PRICES
from .final import blocks
from .planner import plan
from .score import DATA, load


def _campaign(a):
    (t, cat, g), k = a
    rows = []
    for rule, f in PRICES.items():
        c = g.assign(price=np.maximum(2000, f(np.exp(g.subs), g.usual)), trend=0.).to_dict("records")
        real = {x["id"]: x["real"] for x in c}
        views = lambda x: sum(real[i] for i in plan(x, BUDGET, k, sims=50)["ids"])
        rows.append({"week": t, "rule": rule, "gain": np.log(views(c) / views([x | {"mid": 0., "sigma": 1.} for x in c]))})
    return rows


def main():
    m, d = pd.read_pickle(DATA / "v2/lean.pkl"), load("plans", "open")
    d = d[d.subs.notna()].reset_index(drop=True)
    p, b = m.predict(d), d.base.astype(float)
    f = pd.DataFrame(dict(id=d.ch, cut=d.cut, cat=d.cat_h, subs=d.subs, usual=np.exp(b), mid=p.mid, sigma=p.sigma, real=np.exp(b + np.minimum(d.y, np.log(20)))))
    jobs = [((*k, g), m.plan_) for k, g in f.groupby(["cut", "cat"]) if len(g) >= 25]
    with get_context("fork").Pool(6) as pool:
        r = pd.DataFrame([x for q in pool.imap(_campaign, jobs, chunksize=4) for x in q])
    said = lambda g: [round(float(np.exp(v)), 4) for v in blocks(g.week, g.gain)]
    out = {"set": "open", "campaigns": len(jobs), "views against planning on usual views": {"all": said(r)} | {k: said(g) for k, g in r.groupby("rule")}}
    (DATA.parent / "results/v2_by_price.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


if __name__ == "__main__":
    main()
