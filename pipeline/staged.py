"""Test 7: does leaning later money towards early winners help? Rule fixed beforehand on other creators.
Usage: python -m pipeline.staged [test|locked]"""
import json
import sys

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from app.planner import lean

from .config import DATA, GAP, LAST, ROOT, is_locked

FIRST_SHARE, TEAM, TEAMS, BOOT = .25, 8, 4000, 1000


def results(part):
    """Per creator: first paid post and the next three (at least GAP days later), as multiples of usual views."""
    p = pq.read_table(DATA / "posts.parquet", columns=["ch", "date", "views", "paid"]).to_pandas()
    early = set(pd.read_parquet(DATA / "early.parquet").ch)
    keep = {c for c in p.ch.unique() if c not in early and is_locked(c, False) == (part == "locked")}
    p = p[p.ch.isin(keep) & (p.date <= LAST)]
    p["day"] = p.date.to_numpy().astype("datetime64[D]").astype(int)
    p = p.sort_values(["ch", "day"], kind="stable")
    out = []
    for _, g in p.groupby("ch"):
        day, lv, paid = g.day.to_numpy(), np.log(g.views.to_numpy()), g.paid.to_numpy()
        un = np.flatnonzero(~paid)
        ads = [(day[i], lv[i] - np.median(lv[un[:k][-20:]])) for i in np.flatnonzero(paid) if (k := np.searchsorted(un, i)) >= 8]
        later = [r for d, r in ads[1:] if d - ads[0][0] >= GAP][:3] if ads else []
        if len(later) == 3:
            out.append((ads[0][1], *later))
    return np.exp(np.array(out))


def main(part="test"):
    R, rng, out = results(part), np.random.default_rng(11), {}
    for cap in (3, 5, 20):
        a, l = np.minimum(R[:, 0], cap), np.minimum(R[:, 1:], cap).mean(1)

        def even(i):
            return FIRST_SHARE * a[i].mean() + (1 - FIRST_SHARE) * l[i].mean()

        def leaned(i):
            return FIRST_SHARE * a[i].mean() + (1 - FIRST_SHARE) * (lean(a[i]) * l[i]).sum()
        n = np.arange(len(a))
        gain = lambda i: leaned(i) / even(i) - 1
        b = np.quantile([gain(rng.integers(0, len(a), len(a))) for _ in range(BOOT)], [.025, .975])
        T = [rng.choice(len(a), TEAM, replace=False) for _ in range(TEAMS)]
        out[f"capped at {cap}x"] = {"gain": [round(float(x), 4) for x in (gain(n), *b)],
                                    "bad case, even": round(float(np.quantile([even(t) for t in T], .1)), 3),
                                    "bad case, leaning": round(float(np.quantile([leaned(t) for t in T], .1)), 3)}
    out["creators"] = len(R)
    dest = ROOT / "results" if DATA == ROOT / "data" else DATA
    (dest / f"staged_{part}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
