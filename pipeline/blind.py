"""Test 2: a blind sheet for a language model to guess from (answers kept in a separate file), then the score.
Usage: python -m pipeline.blind sheet | score. The saved guesses were made by Claude reading the sheet in a chat."""
import json
import sys

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from .config import DATA, ROOT
from .evaluate import interval
from .features import split

N = 120


def sheet():
    s = split(pd.read_parquet(DATA / "rows.parquet"))["test"]
    s = s[(s.paid > 0)].sample(frac=1, random_state=21).drop_duplicates("ch").head(N).reset_index(drop=True)
    p = pd.read_pickle(DATA / "model.pkl").predict(s)
    cats = pd.read_parquet(DATA / "cats.parquet")["cat"]
    posts = pq.read_table(DATA / "posts.parquet", columns=["ch", "date", "views", "paid"], filters=[("ch", "in", s.ch.tolist())]).to_pandas()
    posts["day"] = posts.date.to_numpy().astype("datetime64[D]").astype(int)
    lines = []
    for i, r in s.iterrows():
        h = posts[(posts.ch == r.ch) & (posts.day <= r.cut)].sort_values("day", kind="stable").tail(20)
        m = np.exp(np.log(h.views) - r.base)
        lines.append(f"{i} {cats[int(r['cat'])][:12]}|usual {np.exp(r.base):,.0f}|subs {np.exp(r.subs):,.0f}|+{int(r.ahead)}d|"
                     + " ".join(f"{x:.2g}{'*' if a else ''}" for x, a in zip(m, h.paid)))
    (DATA / "blind_sheet.txt").write_text("\n".join(lines).replace("nan", "?"))
    s.assign(mid=p.mid)[["ch", "y", "mid", "last5"]].to_parquet(DATA / "blind_answers.parquet")


def score():
    a = pd.read_parquet(DATA / "blind_answers.parquet")
    g = np.log(np.array((ROOT / "results" / "ai_guesses.txt").read_text().split(), float))
    assert len(g) == len(a)
    e = {k: (a.y - v).abs().to_numpy() for k, v in (("our model", a.mid), ("AI guess", g), ("usual views", 0 * a.y), ("last 5", a.last5))}
    cut = lambda o, t: 1 - o.mean() / t.mean()
    out = {"posts": len(a), "average error": {k: round(float(v.mean()), 4) for k, v in e.items()},
           "our error cut": {k: [round(float(cut(e["our model"], e[k])), 4), *interval(cut, e["our model"], e[k])] for k in e if k != "our model"}}
    (ROOT / "results" / "ai_guess.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"sheet": sheet, "score": score}[sys.argv[1]]()
