"""Fair floor test: our plan and a usual-views plan each get a floor set the same way, on 2018 campaigns only.
Floor = the plan's own middle times one number per method: the value 90% of its 2018 campaigns beat. Nothing in the frozen planner changes.
The locked run is a second look at the locked creators: they were first opened on 26 Dec 2026 for results/pass_marks.md."""
import json

import numpy as np
import pandas as pd

from .config import DATA, ROOT
from .evaluate import campaigns, interval

TARGET = .90
METHODS = {"ours": ("ours", "mid"), "usual views": ("usual views", "naive")}      # (views really got, middle forecast)


def score(r, factor):
    block = ((r.week - r.week.min()) // 42).to_numpy()
    keys, out, floors = np.unique(block), {"campaigns": len(r) // r.rule.nunique()}, {}
    for k, (real, mid) in METHODS.items():
        floors[k] = r[mid] * factor[k]
        exact = r[mid] * np.quantile(r[real] / r[mid], 1 - TARGET)      # hindsight: the floor that holds exactly 90% here
        out[k] = {"floor held": round(float((r[real] >= floors[k]).mean()), 3), "average views promised": int(floors[k].mean()),
                  "average views promised if each held exactly 90%": int(exact.mean())}
        floors[k + " exact"] = exact
    for name, end in (("set on 2018", ""), ("if each held exactly 90%", " exact")):
        g = np.log(floors["ours" + end] / floors["usual views" + end])
        means = np.array([g[block == b].mean() for b in keys])
        out[f"our promise vs theirs, {name}"] = [round(float(np.exp(g.mean())), 3), *(round(float(np.exp(v)), 3) for v in interval(np.mean, means))]
        out[f"by price rule, {name}"] = {k: round(float(np.exp(v)), 3) for k, v in g.groupby(r.rule).mean().items()}
    return out


def main():
    d = pd.read_parquet(DATA / "plans_tune.parquet")
    early = campaigns(pd.read_pickle(DATA / "model.pkl"), d[~d.locked].reset_index(drop=True))
    factor = {k: float(np.quantile(early[real] / early[mid], 1 - TARGET)) for k, (real, mid) in METHODS.items()}
    out = {"target": TARGET, "2018 campaigns": len(early) // early.rule.nunique(), "floor as a share of the middle": {k: round(v, 3) for k, v in factor.items()}}
    for part in ("test", "locked"):
        if not (DATA / f"campaigns_{part}.parquet").exists():
            continue                 # a fresh copy has no locked results until `make locked`
        out[part] = score(pd.read_parquet(DATA / f"campaigns_{part}.parquet"), factor)
    (ROOT / "results" / "floors.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
