import warnings
from multiprocessing import get_context
from .compare import *
if __name__ == "__main__":
    _, ev = frames(); F = {k: pd.read_parquet(DATA / f"v2/L4-{k}.parquet") for k in ev}; z = np.load(DATA / "v2/L0-noise.npz")
    base = misses(ev["h2"], F["h2"].mid.to_numpy(), F["h2"].sigma.to_numpy()) | dict(tau2=1., tilt=0., pull=0, smear=.5)
    out = {}
    with get_context("fork").Pool(5) as pool:
        for name in ("plans_tune", "plans"):
            out["v1", name] = run(pool, pools(ev[name], v1cols(pd.read_parquet(DATA / f"v2/L0-{name}.parquet"))), "v1", (z["miss"], z["w"]))
            for q in (.05, .1): out[f"v2 floor {q}", name] = run(pool, pools(ev[name], F[name]), "v2", base | dict(floor_q=q))
    pd.to_pickle(out, DATA / "v2/drift.pkl")
    for v in ("v1", "v2 floor 0.1"):
        a = pd.concat([out[v, "plans_tune"], out[v, "plans"]]); a["r"] = np.log(a.got / a.mid); b = a.groupby((a.week - a.week.min()) // 42).r.median(); print(v, "bias by 6-week block", (np.exp(b) - 1).round(2).tolist(), "typical swing", round(float(b.std()), 3))
        a.loc[:, "size"] = a.got; print("  by campaign category, 2019:", (np.exp(out[v, "plans"].assign(r=lambda d: np.log(d.got / d.mid)).groupby("cat").r.median()) - 1).round(2).to_dict())
    for v in ("v1", "v2 floor 0.05", "v2 floor 0.1"):
        a = pd.concat([out[v, "plans_tune"], out[v, "plans"]], ignore_index=True); a["r"] = np.log(a.got / a.mid); line(v, summary(a[a.week >= T1]))
        for win in (56, 112):                    # only campaigns whose last video was live before this planning day
            med = {t: (lambda s: s.median() * len(s) / (len(s) + 200) if len(s) else 0)(a.r[(a.week <= t - 42) & (a.week > t - 42 - win)]) for t in a.week.unique()}
            f = np.exp(a.week.map(med)); line(f"  + last {win//7} weeks", summary(a.assign(mid=a.mid * f, floor=a.floor * f, high=a.high * f, **({"low": a.low * f} if "low" in a else {}))[a.week >= T1]))
