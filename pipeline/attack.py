"""Attack: one creator in ten buys views on their last five posts before the plan is made. How much money do they win?
Results are judged on what their next paid post really got, which the bought views do not change."""
import json
from multiprocessing import Pool

import numpy as np
import pandas as pd

from app.planner import plan

from .config import DATA, ROOT, TEST
from .evaluate import BUDGET, PRICES, candidates
from .features import FEATURES, day_number, frame, load

BOUGHT, SHARE, POSTS = 4.0, .10, 5
RULE = "price follows followers"      # bought views do not raise the price here, the cheat's best case


def _fake(args):
    ch, p, w, asks = args
    day, out = p["day"].to_numpy(), []
    for i, t in asks:
        q = p.copy()
        v = q["views"].to_numpy().copy()
        j = np.searchsorted(day, t, side="right")
        v[max(0, j - POSTS):j] *= BOUGHT
        q["views"] = v
        out.append(frame(ch, q, w, [(i, t)]))
    return pd.concat([x for x in out if x is not None]) if out else None


def _campaign(args):
    g, pred, noise = args
    c = candidates(g, pred, PRICES[RULE])
    fake = dict(zip(g.ch, g.fake))
    spend = {x["id"]: x["price"] for x in c}
    out = {}
    for k, v in (("ours", c), ("hot lately", [x | {"mean": x["last5"], "mid": x["last5"]} for x in c]), ("usual views", [x | {"mean": 0.0, "mid": 0.0} for x in c])):
        p = plan(v, BUDGET, noise)
        out[k] = sum(spend[i] for i in p.ids if fake[i]) / max(p.spent, 1)
        out[k + " views"] = sum(x["true"] for x in g.to_dict("records") if x["ch"] in p.ids)
    return out


def main():
    m = pd.read_pickle(DATA / "model.pkl")
    d = pd.read_parquet(DATA / "plans.parquet")
    weeks = [day_number(TEST) + 7 * k for k in (1, 7, 13, 19, 25)]
    d = d[~d.locked & d.subs.notna() & d.cut.isin(weeks)].reset_index(drop=True)
    d["true"] = np.exp(d.base + np.minimum(d.y, np.log(20)))
    rng = np.random.default_rng(5)
    d["fake"] = d.ch.isin(rng.choice(d.ch.unique(), int(SHARE * d.ch.nunique()), replace=False))
    P, W = load()
    jobs = []
    for ch, g in d[d.fake].groupby("ch"):
        day, paid = P[ch]["day"].to_numpy(), P[ch]["paid"].to_numpy()
        jobs.append((ch, P[ch], W.get(ch), [(int(np.flatnonzero((day == a) & paid)[0]), t) for a, t in zip(g.day, g.cut)]))
    with Pool(8) as pool:
        bad = pd.concat([x for x in pool.imap(_fake, jobs, chunksize=8) if x is not None])
        after = d.set_index(["ch", "cut"])
        after.loc[bad.set_index(["ch", "cut"]).index, FEATURES] = bad[FEATURES].to_numpy()
        after = after.reset_index()
        out = {"creators cheating": float(SHARE), "views bought on": f"last {POSTS} posts, {BOUGHT:.0f}x"}
        for name, x in (("before", d), ("after", after)):
            pred = m.predict(x)
            r = pd.DataFrame(pool.map(_campaign, [(g, pred.loc[g.index], m.noise_) for _, g in x.groupby(["cut", "cat"]) if len(g) >= 25]))
            out[name] = {"campaigns": len(r)} | {k: round(float(r[k].mean()), 3) for k in ("ours", "hot lately", "usual views")} | {
                k + " views, million": round(float(r[k + " views"].mean() / 1e6), 2) for k in ("ours", "hot lately", "usual views")}
    (ROOT / "results" / "attack.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
