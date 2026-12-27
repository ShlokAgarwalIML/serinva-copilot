"""Does the forecast hold for creators whose titles suggest an Indian audience? The dataset has no country field."""
import json
import re

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from .config import DATA, ROOT, TEST
from .evaluate import interval, per_creator
from .features import split

INDIA = re.compile(r"\bindian?\b|\bhindi\b|\bdesi\b|mumbai|\bdelhi\b|bangalore|bengaluru|hyderabad|chennai|kolkata|\bpune\b|bollywood|\btamil\b"
                   r"|telugu|malayalam|punjabi|marathi|bengali|₹|\brs\.? ?\d|diwali|\bjio\b|flipkart|\bnykaa\b|\bupsc\b|\bssc\b|\bjee\b", re.I)
SHARE, MIN_POSTS = .2, 20      # at least a fifth of pre-2019 titles, so nothing from the test period decides


def main():
    test = split(pd.read_parquet(DATA / "rows.parquet"))["test"]
    p = pq.read_table(DATA / "posts.parquet", columns=["ch", "date", "title"]).to_pandas()
    p = p[(p.date < TEST) & p.ch.isin(set(test.ch))]
    g = p.title.str.contains(INDIA).groupby(p.ch).agg(["mean", "size"])
    d = test[test.ch.isin(g[(g["mean"] >= SHARE) & (g["size"] >= MIN_POSTS)].index)]
    m, out = pd.read_pickle(DATA / "model.pkl"), {}
    for name, x in (("all posts", d), ("paid posts", d[d.paid > 0])):
        f = m.predict(x)
        ours, usual = per_creator(x, (x.y - f.mid).abs()), per_creator(x, x.y.abs())
        cut = lambda a, b: 1 - a.mean() / b.mean()
        out[name] = {"creators": int(x.ch.nunique()), "posts": len(x),
                     "error cut vs usual views": [round(float(cut(ours, usual)), 4), *interval(cut, ours, usual)],
                     "80% range held": round(float(np.mean(per_creator(x, (x.y >= f.lo) & (x.y <= f.hi)))), 4)}
    (ROOT / "results" / "india.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


if __name__ == "__main__":
    main()
