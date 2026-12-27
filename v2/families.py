"""Four different kinds of model, all trained before July 2018. Saves their forecasts for every row we score."""
import sys, time
import numpy as np, pandas as pd
from pipeline.model import weights, CAP
from .features import *
from .score import *
from .sponsored import EB, fold
X = CORE + [f for f in NEW if f not in AGE] + EB
CATS = ["cat_h", "month"]

def frames():
    """Training rows, then every row anyone will ask about: ads in H2 2018 and 2019, and the campaign pools."""
    j = lambda n: pd.concat([load(n), pd.read_parquet(DATA / f"v2/eb-{n}.parquet")], axis=1)
    p = parts(j("rows")); ads = lambda d: d[d.paid > 0]
    return p["train"], {"h2": ads(p["h2"]), "dev": ads(p["dev"]), "plans": j("plans"), "plans_tune": j("plans_tune")}

class Prep:
    """For the linear and neural models: fill gaps, tame extremes, standardise. Learned on training rows only."""
    def __init__(s, t):
        s.med = t[X].median(); a = t[X].fillna(s.med); s.lo, s.hi = a.quantile(.005), a.quantile(.995); a = a.clip(s.lo, s.hi, axis=1); s.m, s.s = a.mean(), a.std() + 1e-6
        s.cats = np.unique(t.cat_h)
    def __call__(s, d):
        a = ((d[X].fillna(s.med).clip(s.lo, s.hi, axis=1) - s.m) / s.s).to_numpy("f4")
        return np.hstack([a, (d.cat_h.to_numpy()[:, None] == s.cats).astype("f4"), (d.month.to_numpy()[:, None] == np.arange(1, 13)).astype("f4")])

def lgbm(t, w, obj="l1", seed=0, n=900, **k):
    import lightgbm as lgb
    return lgb.LGBMRegressor(objective=obj, n_estimators=n, learning_rate=.03, num_leaves=47, min_child_samples=300, reg_lambda=10, colsample_bytree=.4, subsample=.7, subsample_freq=1, seed=seed, verbose=-1, **k).fit(t[X], t.y, sample_weight=w)

def f_lgbm(t, w): return [lgbm(t, w, seed=s).predict for s in (0, 1)], X
def f_cat(t, w):
    from catboost import CatBoostRegressor, Pool as P
    fix = lambda d: d[X].assign(**{c: d[c].astype(int) for c in CATS})
    m = CatBoostRegressor(loss_function="MAE", iterations=900, learning_rate=.08, depth=7, l2_leaf_reg=8, rsm=.5, random_seed=0, verbose=0, allow_writing_files=False, thread_count=5).fit(P(fix(t), t.y, cat_features=CATS, weight=w))
    return [lambda d: m.predict(fix(d))], None
def f_line(t, w):
    from sklearn.preprocessing import SplineTransformer
    pr = Prep(t); n = len(X) - DIM
    sp = SplineTransformer(n_knots=5, degree=2, knots="quantile", include_bias=False, dtype=np.float32) if False else SplineTransformer(n_knots=5, degree=2, include_bias=False)
    A0 = pr(t); num = [i for i, f in enumerate(X) if not f.startswith("e") or not f[1:].isdigit()]; sp.fit(A0[:200000, num])
    B = lambda A: np.hstack([np.ones((len(A), 1), "f4"), A, sp.transform(A[:, num]).astype("f4")])
    y, G = t.y.to_numpy(), B(A0); b = np.zeros(G.shape[1]); r = y.copy()
    for _ in range(8):                                  # Huber by reweighted ridge
        h = w / np.maximum(np.abs(r), .3); h /= h.mean(); GW = G * h[:, None].astype("f4")
        b = np.linalg.solve((GW.T @ G).astype("f8") + 200 * np.eye(len(b)), (GW.T @ y).astype("f8")); r = y - G @ b
    return [lambda d: B(pr(d)) @ b], None
def f_mlp(t, w):
    from sklearn.neural_network import MLPRegressor
    pr = Prep(t); A = pr(t); ms = [MLPRegressor(hidden_layer_sizes=(96, 48), alpha=3e-3, batch_size=2048, learning_rate_init=7e-4, max_iter=5, random_state=s, early_stopping=False).fit(A, t.y.clip(-2, 2), sample_weight=w / w.mean()) for s in (0, 1, 2)]
    return [lambda d, m=m: m.predict(pr(d)) for m in ms], None
def f_q(t, w): 
    a, b = lgbm(t, w, "quantile", alpha=.1, n=500), lgbm(t, w, "quantile", alpha=.9, n=500); return {"q10": a.predict, "q90": b.predict}
def f_size(t, w):
    """How large misses tend to be, learned from creators the point model had not seen; and the plain average for totals."""
    o = np.zeros(len(t)); k = fold(t.ch)
    for i in range(3):
        g = k % 3 == i; o[g] = lgbm(t[~g], weights(t[~g]), n=300).predict(t.loc[g, X])
    s = lgbm(t.assign(y=(t.y - o).abs().clip(upper=3)), w, "l2", n=300)
    m = lgbm(t.assign(y=np.minimum(np.exp(t.y), CAP)), w, "poisson", n=400)
    return {"size": s.predict, "mean": m.predict}

if __name__ == "__main__":
    import warnings; warnings.filterwarnings("ignore")
    for name in sys.argv[1:]:
        s = time.time(); t, ev = frames(); w = weights(t); r = globals()["f_" + name](t, w)
        if isinstance(r, dict): out = {k: {n: f(v[X]) for n, f in r.items()} for k, v in ev.items()}
        else: out = {k: {name: np.mean([f(v[X] if r[1] else v) for f in r[0]], 0)} for k, v in ev.items()}
        for k, v in out.items():
            for n, a in v.items(): np.save(DATA / "v2" / f"p-{n}-{k}.npy", np.asarray(a, "f4"))
        if name in out["h2"]: print(f"{name:6s} H2-2018 {point(ev['h2'], out['h2'][name])['mae']:.4f}   2019 {point(ev['dev'], out['dev'][name])['mae']:.4f}   {time.time()-s:.0f}s", flush=True)
        else: print(name, "done", round(time.time() - s), "s", flush=True)
