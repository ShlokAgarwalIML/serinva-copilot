"""Two extra kinds of past-only signal: how posts across the whole category have been doing lately, and the channel's own dated weekly view counts."""
import numpy as np, pandas as pd
from .score import *
PULSE = ["p28", "p28_cat", "p7_cat", "p28_ads", "wv1", "wv2", "wv4", "wv8", "wv_sd", "wv_year", "sub_wk"]

def build():
    R = load(); y = R.y.clip(-2, 2).to_numpy(); day = R.day.to_numpy().astype(int); lo, N = day.min() - 1, day.max() - day.min() + 2; w = cw(R)
    def roll(mask, n):
        s, c = (np.cumsum(np.bincount(day[mask] - lo, v, N)) for v in ((y * w)[mask], w[mask]))
        at = lambda a, t: a[np.clip(t - lo, 0, N - 1)]
        return lambda t: (at(s, t) - at(s, t - n)) / np.maximum(at(c, t) - at(c, t - n), 1e-3)
    cats = {c: (R.cat_h == c).to_numpy() for c in R.cat_h.unique()}; allp, ads = np.ones(len(R), bool), (R.paid > 0).to_numpy()
    r28, a28 = roll(allp, 28), roll(ads, 28); c28, c7 = {c: roll(m, 28) for c, m in cats.items()}, {c: roll(m, 7) for c, m in cats.items()}
    W = pd.read_parquet(DATA / "weekly.parquet").dropna(); W = W[W.ch.isin(set(R.ch.unique()))]; W["day"] = W.week.to_numpy().astype("datetime64[D]").astype(int)
    W = {c: (g.day.to_numpy(), g.views.to_numpy(), g.subs.to_numpy()) for c, g in W.groupby("ch")}
    for n in ("rows", "plans", "plans_tune"):
        d = load(n); t = d.cut.to_numpy().astype(int); o = np.full((len(d), 11), np.nan, "f4"); o[:, 0], o[:, 3] = r28(t), a28(t)
        for c in cats: k = (d.cat_h == c).to_numpy(); o[k, 1], o[k, 2] = c28[c](t[k]), c7[c](t[k])
        for i, (c, q, b) in enumerate(zip(d.ch.to_numpy(), t, d.base.to_numpy())):
            if c in W:
                wk, v, s = W[c]; j = np.searchsorted(wk, q, side="right") - 1
                if j >= 9 and q - wk[j] <= 21:
                    g = np.log(np.maximum(np.diff(v[j - 8:j + 1]), 0) + 1); f = lambda m: np.log(max(v[j] - v[j - m], 0) / m + 1) - b
                    o[i, 4:9] = g[-1] - b, f(2), f(4), f(8), g.std(); o[i, 9] = f(4) - f(52) if j >= 52 else np.nan; o[i, 10] = np.log(max(s[j], 1) / max(s[j - 1], 1))
        pd.DataFrame(o, columns=PULSE).to_parquet(DATA / f"v2/pulse-{n}.parquet")
if __name__ == "__main__": build()
