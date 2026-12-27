"""Test 7 on Lean v2: later money leans towards creators whose first post beat Lean v2's forecast. v1's version compared with usual views.
What is measured is unchanged: later views per rupee when price follows usual views. Same rule (app.planner.lean), nothing tuned.
Usage: python -m v2.staged [open|locked]"""
import json
import sys

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from app.planner import lean
from pipeline.config import GAP
from pipeline.staged import BOOT, FIRST_SHARE, TEAM, TEAMS
from .score import DATA, T1, load


def results(which):
    """Per creator: first ad, the same ad against Lean v2's forecast, and the next three ads, as multiples of usual views."""
    m, rows = pd.read_pickle(DATA / "v2/lean.pkl"), load("rows", which)
    rows = rows[rows.paid > 0]
    if which == "open":
        rows = rows[rows.cut >= T1]              # Lean v2 learned from these creators' earlier ads
    fore = dict(zip(zip(rows.ch, rows.day.astype(int)), m.predict(rows).mid))
    p = pq.read_table(DATA / ("v2" if which == "open" else "v2_locked") / "posts.parquet", columns=["ch", "date", "views", "paid"]).to_pandas()
    p = p[p.ch.isin(set(rows.ch))]
    p["day"] = p.date.to_numpy().astype("datetime64[D]").astype(int)
    out = []
    for ch, g in p.sort_values(["ch", "day"], kind="stable").groupby("ch"):
        day, lv, paid = g.day.to_numpy(), np.log(g["views"].to_numpy()), g.paid.to_numpy()
        un = np.flatnonzero(~paid)
        ads = [(day[i], lv[i] - np.median(lv[un[:k][-20:]])) for i in np.flatnonzero(paid) if (k := np.searchsorted(un, i)) >= 8 and (ch, day[i]) in fore]
        later = [r for d, r in ads[1:] if d - ads[0][0] >= GAP][:3] if ads else []
        if len(later) == 3:
            out.append((ads[0][1], ads[0][1] - fore[ch, ads[0][0]], *later))
    return np.exp(np.array(out))


def main(which="open"):
    R, rng, out = results(which), np.random.default_rng(11), {}
    for cap in (3, 5, 20):
        a, l = np.minimum(R[:, 0], cap), np.minimum(R[:, 2:], cap).mean(1)
        for name, sig in (("against Lean v2 forecast", np.minimum(R[:, 1], cap)), ("against usual views (v1's rule)", a)):
            even = lambda i: FIRST_SHARE * a[i].mean() + (1 - FIRST_SHARE) * l[i].mean()
            leaned = lambda i: FIRST_SHARE * a[i].mean() + (1 - FIRST_SHARE) * (lean(sig[i]) * l[i]).sum()
            gain, n = (lambda i: leaned(i) / even(i) - 1), np.arange(len(a))
            b = np.quantile([gain(rng.integers(0, len(a), len(a))) for _ in range(BOOT)], [.025, .975])
            T = [rng.choice(len(a), TEAM, replace=False) for _ in range(TEAMS)]
            out.setdefault(f"capped at {cap}x", {})[name] = {"gain": [round(float(x), 4) for x in (gain(n), *b)], "bad case, even": round(float(np.quantile([even(t) for t in T], .1)), 3),
                                                              "bad case, leaning": round(float(np.quantile([leaned(t) for t in T], .1)), 3)}
    out["creators"] = len(R)
    (DATA.parent / f"results/v2_staged_{which}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


if __name__ == "__main__":
    main(*sys.argv[1:])
