"""Step 5: choose on shrunk forecasts, and simulate campaigns in which creators can have a bad month together.
Uses v1's search (app.planner._pick) unchanged; only the numbers going in and the simulation differ."""
import numpy as np

from app.planner import MAX_CREATORS, _pick

SIMS = 2000


def prepare(c, k):
    """Uncertain forecasts move most towards the group's average, so a lucky guess cannot win a place by itself."""
    s2 = np.array([x["sigma"] for x in c]) ** 2
    lift = np.array([x["mid"] for x in c])
    w = 1 / (s2 + k["tau2"])
    prior = (w * lift).sum() / w.sum()
    keep = k["tau2"] / (k["tau2"] + k["pull"] * s2)
    mid = prior + keep * (lift - prior) + k["tilt"]
    # average = middle plus the lift that skewed misses give (smearing), so totals add up
    return [x | {"mid": float(m), "mean": float(m + k["smear"] * v)} for x, m, v in zip(c, mid, s2)]


def plan(c, budget, k, seed=0, sims=SIMS):
    c = prepare(c, k)
    got = _pick(c, budget, MAX_CREATORS)
    if not got:
        return None
    rng = np.random.default_rng(seed)
    mid, sig, use = (np.array([x[n] for x in got]) for n in ("mid", "sigma", "usual"))
    e = rng.choice(k["miss"], (sims, len(got)), p=k["miss_w"])
    shock = rng.choice(k["shock"], (sims, 1), p=k["shock_w"])          # one draw per campaign: its week and category
    draws = use * np.exp(np.clip(mid + sig * (e + shock), -4, np.log(20)))
    total = draws.sum(1)
    q = np.quantile(total, [k["floor_q"], .1, .5, .9])
    return dict(ids={x["id"] for x in got}, spent=sum(x["price"] for x in got), floor=q[0], low=q[1], mid=q[2], high=q[3])
