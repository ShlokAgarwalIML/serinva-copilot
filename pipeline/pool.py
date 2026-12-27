"""The creators used in the demo: a random draw, never chosen by how their posts did, plus likely-Indian creators."""
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from .config import DATA, TEST
from .features import day_number
from .india import INDIA

DATES = [day_number(TEST) + 7 * k for k in (2, 8, 14, 20, 25)]      # Rewind dates
WANT = {"Howto & Style": 70, "Science & Technology": 25, "Gaming": 30, "People & Blogs": 30, "Entertainment": 15, "Education": 15,
        "Sports": 10, "Travel & Events": 5}


def main():
    d = pd.read_parquet(DATA / "plans.parquet")
    d = d[~d.locked & d.subs.notna() & d.cut.isin(DATES)]
    n = d.groupby("ch").cut.nunique()
    ok = set(n[n >= 4].index)
    t = pq.read_table(DATA / "posts.parquet", columns=["ch", "date", "title", "cat"], filters=[("ch", "in", list(set(d.ch)))]).to_pandas()
    t = t[t.date < TEST]
    g = t.groupby("ch").agg(cat=("cat", "last"), n=("title", "size"), india=("title", lambda x: x.str.contains(INDIA).mean()))
    rng, pick = np.random.default_rng(12), []
    for cat, k in WANT.items():
        c = sorted(x for x in g[(g["cat"] == cat) & (g.n >= 30)].index if x in ok)
        pick += list(rng.choice(c, min(k, len(c)), replace=False))
    many = set(n[n >= 2].index)
    pick += sorted(c for c in g[(g.india >= .2) & (g.n >= 30)].index if c in many and c not in pick)
    order = rng.permutation(len(pick))
    out = pd.DataFrame({"alias": [f"C{i + 1:03d}" for i in range(len(pick))], "ch": [pick[i] for i in order]})
    out["india"] = out.ch.map(g.india) >= .2
    out["cat"] = out.ch.map(g["cat"])
    out.to_parquet(DATA / "pool.parquet", index=False)
    with open(DATA / "pool_titles.txt", "w") as f:
        for r in out.itertuples():
            s = t[t.ch == r.ch].tail(100).title
            f.write(f"{r.alias} {r.cat[:9]}|" + " ~ ".join(x[:46].strip() for x in s.sample(6, random_state=1)) + "\n")
    print(len(out), "creators;", int(out.india.sum()), "likely Indian")


if __name__ == "__main__":
    main()
