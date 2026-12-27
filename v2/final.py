"""The scorecard: v1 as published, v1 without its leak, Lean v2, on the same ads and campaigns. Nothing is fitted here.
Usage: V2_SET=locked python -m v2.final locked   (once)   or   python -m v2.final open   (rehearsal)"""
import hashlib
import json
import re
import sys
import warnings
from multiprocessing import get_context

import numpy as np
import pandas as pd

from app.planner import plan as plan_v1
from pipeline.evaluate import BUDGET, PRICES, most_followed
from .campaigns import RULES, plan_v2, pools, run, summary
from .score import *

NOISE, SEEDS = .30, 5
QUARTER = lambda day: pd.to_datetime(pd.Series(np.asarray(day)).astype(int), unit="D").dt.quarter.to_numpy()


def v1cols(p):
    return pd.DataFrame(dict(mid=p.mid.to_numpy(), mean=p["mean"].to_numpy(), width=((p.hi - p.lo) / 2).to_numpy()), dtype="f8")


def _noisy(a):
    """Every quote moved at random by up to 30%; all three ways of choosing see the same quotes."""
    n, (t, cat, g), k = a
    out = []
    for i, rule in enumerate(RULES):
        for s in range(SEEDS):
            q = np.random.default_rng([n, i, s]).uniform(1 - NOISE, 1 + NOISE, len(g))
            c = g.assign(price=np.maximum(2000, PRICES[rule](np.exp(g.subs), g.usual) * q)).to_dict("records")
            real = {x["id"]: x["real"] for x in c}
            hot = plan_v1([x | {"mid": x["last5"], "mean": x["last5"], "width": 1.} for x in c], BUDGET, (np.zeros(1), np.ones(1))).ids
            p = plan_v2(c, BUDGET, k)
            v = {"ours": p["ids"], "most followed": most_followed(c), "hot lately": hot}
            out.append({m: sum(real[x] for x in ids) for m, ids in v.items()} | dict(rule=rule, week=t, held=sum(real[x] for x in p["ids"]) >= p["floor"]))
    return out


def blocks(week, x, seed=0):
    """Average with a 95% interval from resampling whole 6-week blocks."""
    b = pd.Series(np.asarray(x, float)).groupby((np.asarray(week) - np.min(week)) // 42)
    s, n = b.sum().to_numpy(), b.size().to_numpy()
    r = np.random.default_rng(seed)
    z = [s[i].sum() / n[i].sum() for i in (r.integers(0, len(s), len(s)) for _ in range(3000))]
    return [float(np.mean(x)), *map(float, np.quantile(z, [.025, .975]))]


def check_frozen():
    """Every file the result depends on must match the fingerprints committed before the run."""
    marks = re.findall(r"^- (\S+) ([0-9a-f]{64})$", (DATA.parent / "results/v2_pass_marks.md").read_text(), re.M)
    assert len(marks) >= 14, "fingerprints missing"
    for f, h in marks:
        assert hashlib.sha256((DATA.parent / f).read_bytes()).hexdigest() == h, f"{f} changed after it was frozen"


def main(which):
    warnings.filterwarnings("ignore")
    if which == "locked":
        check_frozen()
        (DATA.parent / "results/v2_locked.json").open("x").close()       # fails if the locked look was already taken
    lean, v1, fair = (pd.read_pickle(DATA / f) for f in ("v2/lean.pkl", "v1_frozen/model.pkl", "v2/v1_fair.pkl"))
    rows, pl = load("rows", which), load("plans", which)
    d = parts(rows)["dev"]
    d = d[d.paid > 0]
    fix = lambda x: x.assign(cat=x.cat_h)
    M = {"v1 published (leaked)": (v1, lambda x: x), "v1 fair (leak removed)": (fair, fix), "Lean v2": (lean, lambda x: x)}
    P = {n: m.predict(f(d)) for n, (m, f) in M.items()}
    Q = {n: m.predict(f(pl)) for n, (m, f) in M.items()}
    out = {"set": which, "ads": len(d), "creators": int(d.ch.nunique()), "models": {}}
    R = {}
    with get_context("fork").Pool(8) as pool:
        for n, (m, _) in M.items():
            R[n] = run(pool, pools(pl, Q[n]), "v2", m.plan_) if n == "Lean v2" else run(pool, pools(pl, v1cols(Q[n])), "v1", m.noise_)
        noisy = pd.DataFrame([r for rs in pool.imap(_noisy, [(i, g, lean.plan_) for i, g in enumerate(pools(pl, Q["Lean v2"]))], chunksize=2) for r in rs])
    out["campaigns"] = len(R["Lean v2"])
    for n in M:
        r, s = R[n], summary(R[n])
        out["models"][n] = point(d, P[n].mid) | band(d, P[n].lo, P[n].hi) | {
            "error cut vs usual views": gain(d, P[n].mid, 0 * d.y), "error cut vs last 5": gain(d, P[n].mid, d.last5),
            "floor held": blocks(r.week, r.got >= r.floor), "floor held by rule": {k: s[k]["floor"] for k in RULES},
            "campaign bias": s["all"]["bias"], "campaign bias by rule": {k: s[k]["bias"] for k in RULES}, "bias of all campaigns added up": s["all"]["total"],
            "promise per 10 lakh spent": s["all"]["promise"], "typical campaign views": s["all"]["got"]}
    L = P["Lean v2"]
    out["Lean v2 error cut vs v1 fair"] = gain(d, L.mid, P["v1 fair (leak removed)"].mid)
    out["Lean v2 error cut vs v1 published"] = gain(d, L.mid, P["v1 published (leaked)"].mid)
    qd, r = QUARTER(d.day), R["Lean v2"]
    qw = QUARTER(r.week)
    out["quarters"] = {f"Q{q} 2019": {"ads": int((qd == q).sum()), "mae": point(d[qd == q], L.mid[qd == q])["mae"], "error cut vs usual views": gain(d[qd == q], L.mid[qd == q], 0 * d.y[qd == q]),
                                      "80% range": band(d[qd == q], L.lo[qd == q], L.hi[qd == q])["cover"], "campaigns planned": int((qw == q).sum()),
                                      "floor held": float((r.got >= r.floor)[qw == q].mean()) if (qw == q).any() else None} for q in (1, 2, 3)}
    out["quotes moved up to 30%"] = {"floor held": float(noisy.held.mean())} | {
        f"views vs {k}": {g: [float(np.exp(v)) for v in blocks(x.week, np.log(x.ours / x[k]))] for g, x in [("all", noisy), *noisy.groupby("rule")]} for k in ("most followed", "hot lately")}
    a = out["models"]["Lean v2"]
    out["pass marks"] = {"1. at least 5% lower error than usual views": bool(a["error cut vs usual views"][0] >= .05), "2. no more than 1% worse than fair v1": bool(out["Lean v2 error cut vs v1 fair"][0] >= -.01),
                         "3. 80% range holds 77-83%": bool(.77 <= a["cover"] <= .83), "4. floor holds 85-95%": bool(.85 <= a["floor held"][0] <= .95), "5. most-likely bias within 5%": bool(abs(a["campaign bias"]) <= .05)}
    out = json.loads(json.dumps(out, default=float))
    (DATA.parent / f"results/v2_{which}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
