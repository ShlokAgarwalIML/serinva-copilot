"""Test 2 for Lean v2: the locked ads Gemini forecast, in question order. 300 were planned, 255 were answered before the free limit ran out,
and the stop was fixed before anything was scored. Nothing is fitted, and v2.final is not run again. Usage: python -m v2.test2 [another model's name]"""
import json
import sys

import numpy as np
import pandas as pd

from pipeline.config import DATA
from pipeline.features import split
from .final import check_frozen
from .score import load

sys.path.insert(0, str(DATA.parent / "scripts"))
import test2_llm_baseline as t                      # noqa: E402

if len(sys.argv) > 1:
    t.MODEL = sys.argv[1]
    t.RAW = t.ROOT / "results" / f"test2_raw_{t.MODEL}.jsonl"
THEM = t.MODEL


def rows():
    """The 300 posts as Lean v2 sees them, in question order."""
    s = split(pd.read_parquet(DATA / "rows.parquet"))["locked"]
    s = s[s.paid > 0].sample(frac=1, random_state=t.SEED).drop_duplicates("ch").head(t.N).reset_index(drop=True)
    a = pd.read_parquet(t.ANSWERS)
    assert (a.ch == s.ch).all() and np.allclose(a.y, s.y), "not the posts Gemini was asked about"
    d = load("rows", "locked")
    d = d[d.ch.isin(set(s.ch)) & (d.paid > 0)].assign(k=lambda x: x.y.astype(float).round(4))
    m = s[["ch", "day", "cut", "y"]].assign(k=s.y.astype(float).round(4), at=range(len(s))).merge(d.drop(columns="y").assign(y2=d.y), on=["ch", "day", "cut", "k"], how="left").drop_duplicates("at")
    assert len(m) == t.N and m.y2.notna().all(), f"{int(m.y2.isna().sum())} posts have no Lean v2 row"
    return m.reset_index(drop=True)


def main():
    check_frozen()
    m = rows()
    p = pd.read_pickle(DATA / "v2/lean.pkl").predict(m)
    asked = [json.loads(x) for x in t.RAW.read_text().splitlines()]
    assert {x["model"] for x in asked} == {t.MODEL}, "models are never mixed"
    done = {int(k): v for x in asked for k, v in x["forecasts"].items()}
    size = {int(k): len(x["forecasts"]) for x in asked for k in x["forecasts"]}
    n = len(done)
    assert sorted(done) == list(range(n)), "answers are missing in the middle"
    m, p = m.head(n), p.head(n)
    y, g = m.y.to_numpy(float), np.log(np.array([done[i] for i in range(n)]))
    M = {"Lean v2": p[["lo", "mid", "hi"]].to_numpy(), THEM: g, "usual views": np.zeros((n, 3))}
    def table(k):
        out = {}
        for n, v in M.items():
            lo, mid, hi = v[k].T
            e = np.abs(y[k] - mid)
            out[n] = {"log MAE": e.mean(), "median miss, times": np.exp(np.median(e)), "median actual / forecast": np.exp(np.median(y[k] - mid))}
            if n != "usual views":
                out[n] |= {"80% range held": ((y[k] >= lo) & (y[k] <= hi)).mean(), "average width (log)": (hi - lo).mean(), "typical width, high / low": np.exp(np.median(hi - lo)),
                           "range score, lower is better": (hi - lo + 10 * (np.maximum(lo - y[k], 0) + np.maximum(y[k] - hi, 0))).mean()}
        a, b = (np.abs(y[k] - M[n][k][:, 1]) for n in ("Lean v2", THEM))
        i = np.random.default_rng(0).integers(0, len(a), (5000, len(a)))
        s = 1 - a[i].mean(1) / b[i].mean(1)
        d = a - b
        flips = np.random.default_rng(1).choice([-1., 1.], (20000, len(d))) @ d
        out["closer on"] = {"Lean v2": int((d < 0).sum()), THEM: int((d > 0).sum())}
        out["paired p-value"] = (1 + (np.abs(flips) >= abs(d.sum()) - 1e-9).sum()) / 20001      # sign-flip test on the error differences
        out["Lean v2 error lower by"] = [1 - a.mean() / b.mean(), *np.quantile(s, [.025, .975])]
        q = [M[n][k][:, 2] - M[n][k][:, 0] + 10 * (np.maximum(M[n][k][:, 0] - y[k], 0) + np.maximum(y[k] - M[n][k][:, 2], 0)) for n in ("Lean v2", THEM)]
        out["Lean v2 range score lower by"] = [1 - q[0].mean() / q[1].mean(), *np.quantile(1 - q[0][i].mean(1) / q[1][i].mean(1), [.025, .975])]
        return out
    at = np.arange(n)
    out = {"label": "Another look at locked creators, nothing tuned", "model": t.MODEL, "posts planned": t.N, "posts answered": n, "all answered": table(at), **({f"asked {b} at a time ({sum(v == b for v in size.values())} posts)": table(np.array([i for i in at if size[i] == b])) for b in sorted(set(size.values()))} if len(set(size.values())) > 1 else {})}
    for x in [out["all answered"]]:
        lo, hi = x["Lean v2 error lower by"][1:]
        out["verdict on error"] = "Lean v2 wins" if lo > 0 else "Gemini wins" if hi < 0 else "too close to call"
        lo, hi = x["Lean v2 range score lower by"][1:]
        out["verdict on ranges"] = "Lean v2 wins" if lo > 0 else "Gemini wins" if hi < 0 else "too close to call"
    out = json.loads(json.dumps(out, default=float), parse_float=lambda v: round(float(v), 6))
    (DATA.parent / f"results/test2_lean_v2{'_' + t.MODEL if len(sys.argv) > 1 else ''}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
