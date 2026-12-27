import json, warnings
from multiprocessing import get_context
from .compare import *
from .stack import conform, apply, get
warnings.filterwarnings("ignore")
if __name__ == "__main__":
    _, ev = frames(); h, d = ev["h2"], ev["dev"]; KEYS = ("h2", "dev", "plans"); rows, S, preds = [], {}, {}
    def v1style(M, lo, hi, mean, noise): return {k: pd.DataFrame(dict(mid=M[k], lo=lo[k], hi=hi[k], mean=mean[k])) for k in KEYS}, noise
    def own(mid, size, mean, const=True):
        b = wq(h.y.to_numpy() - mid["h2"], cw(h), .5) if const else 0.; mid = {k: mid[k] + b for k in KEYS}; z = {k: (mid[k], mid[k], mid[k], size[k]) for k in KEYS}; c = conform("sigma", h, *z["h2"])
        r = {k: apply("sigma", c, ev[k], *z[k]) for k in KEYS}; w = cw(h); sc = np.log(np.average(np.minimum(np.exp(h.y), 20), weights=w) / np.average(mean["h2"], weights=w))
        F = {k: pd.DataFrame(dict(mid=mid[k], lo=r[k][0], hi=r[k][1], mean=np.log(mean[k]) + sc, sigma=(r[k][1] - r[k][0]) / 2.563)) for k in KEYS}
        e = ((h.y.to_numpy() - F["h2"].mid) / ((F["h2"].hi - F["h2"].lo) / 2)).clip(-3, 3).to_numpy(); return F, (e, w / w.sum())
    for s, n in (("0", "v1 as published"), ("0f", "v1 without the unmade video"), ("1", "1 past content"), ("2", "2 + sponsored gap"), ("3", "3 + video age")):
        z = np.load(DATA / f"v2/L{s}-noise.npz"); S[n] = {k: pd.read_parquet(DATA / f"v2/L{s}-{k}.parquet").reset_index(drop=True) for k in KEYS}, (z["miss"], z["w"])
    L4 = {k: pd.read_parquet(DATA / f"v2/L4-{k}.parquet") for k in KEYS}; S["4 four families + ranges"] = own({k: L4[k].mid.to_numpy() for k in KEYS}, {k: get("size", k) for k in KEYS}, {k: get("mean", k) for k in KEYS}, False)
    S["5 + campaign totals"] = S["4 four families + ranges"]
    lean = own(*({k: get(n, k) for k in KEYS} for n in ("leanmid", "leansize", "leanmean"))); S["lean v2"] = lean; R = {}
    with get_context("fork").Pool(8) as pool:
        for n, (F, noise) in S.items():
            if n[0] in "5l":
                k = misses(h, F["h2"].mid.to_numpy(), F["h2"].sigma.to_numpy()) | dict(tau2=1., tilt=0., pull=0, smear=.5, floor_q=.1); r = run(pool, pools(ev["plans"], F["plans"]), "v2", k)
            else: r = run(pool, pools(ev["plans"], v1cols(F["plans"])), "v1", noise)
            s, R[n] = summary(r), r; q = point(d, F["dev"].mid) | band(d, F["dev"].lo, F["dev"].hi) | {"h2_mae": point(h, F["h2"].mid)["mae"], "bias": s["all"]["bias"], "bias_rules": [round(s[x]["bias"], 3) for x in RULES], "total": s["all"]["total"], "floor": s["all"]["floor"], "floor_rules": [round(s[x]["floor"], 3) for x in RULES], "promise": s["all"]["promise"], "views": s["all"]["got"], "in80": s["all"]["in80"],
                "vs v1": gain(d, F["dev"].mid, S["v1 as published"][0]["dev"].mid), "vs fair v1": gain(d, F["dev"].mid, S["v1 without the unmade video"][0]["dev"].mid), "vs usual": gain(d, F["dev"].mid, 0 * d.y)}
            preds[n] = F["dev"].mid.to_numpy(); q = json.loads(json.dumps(q, default=float)); rows.append({"step": n} | q)
            print(f"{n:28s} MAE {q['mae']:.4f} miss {q['miss']:.3f} in2x {q['in2']:.3f} small {q['small']:.4f} | cover {q['cover']:.3f} width {q['width']:.3f} | bias {q['bias']:+.3f} {q['bias_rules']} floor {q['floor']:.3f} {q['floor_rules']} promise {q['promise']/1e5:.2f} views {q['views']/1e5:.2f} | H2 {q['h2_mae']:.4f} | vs v1 {np.round(q['vs v1'],4)} fair {np.round(q['vs fair v1'],4)} usual {np.round(q['vs usual'],4)}", flush=True)
    a = R["v1 as published"]
    for n in ("5 + campaign totals", "lean v2"):
        b = R[n]; key = ((a.week - a.week.min()) // 42).to_numpy(); g = lambda x: np.array([x[key == i].mean() for i in np.unique(key)])
        for lab, x in (("views", np.log(b.got / a.got).to_numpy()), ("promise per rupee", np.log((b.floor / b.spent) / (a.floor / a.spent)).to_numpy())): m = g(x); print(n, lab, "vs v1", round(float(np.exp(x.mean())), 3), "6-week blocks", np.exp(m).round(3).tolist())
        q = np.linspace(.05, .3, 1); f = lambda r: float(np.quantile(r.got / r.floor, .1)); print("  promise per rupee if both held exactly 90%:", round(float(np.exp(x.mean())) * f(b) / f(a), 3))
    old = (np.exp(d.age) >= 180).to_numpy()
    for lab, m in (("180+ days old", old), ("under 180", ~old)): print(lab, m.sum(), "ads: lean v2 vs usual", np.round(gain(d[m], preds["lean v2"][m], 0 * d.y[m]), 4), "v1", np.round(gain(d[m], preds["v1 as published"][m], 0 * d.y[m]), 4))
    (DATA.parent / "results/v2_ladder.json").write_text(json.dumps(rows, indent=1))
