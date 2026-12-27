"""Turns a brief and a budget of any size into a roster: how many creators, how many posts each, what to promise, and what to leave unspent.
Forecasts are Lean v2's and are never changed here. What is maximised is qualified views: views x how well the creator suits the product.

A candidate: id, usual, mid, sigma (Lean v2), price per post, fit (0-1), age ('good' or 'unclear')."""
import numpy as np

from .language import rupees

SIMS = 2000
REPEAT = (1, .99, .95, .94)     # views of a creator's 2nd to 4th ad against the first, measured on ads from July to December 2018
SAME = .19                      # how alike two misses by one creator are, same ads
UNCLEAR = .7                    # a viewer whose age we cannot tell counts for less
UNCLEAR_CAP = .15               # and such a creator gets at most this share
WAVES_FROM, WAVE_FIT, WAVE_SIGMA = 2_500_000, .7, .95     # repeat posts: big budgets, close fit, steady results
SMALL, MOST = 4, 60
DEAR = 2.                       # never pay more than twice what the other suitable creators cost for the same qualified views


def slots(budget):
    """How many creators a budget should be spread over: 3 at ₹25,000, 13 at ₹10 lakh, 24 at ₹50 lakh, 42 at ₹2 crore, 60 at ₹5 crore."""
    return int(np.clip(round(5 * (budget / 1e5) ** .4), 3, MOST))


def share_cap(budget):
    """The most one creator may get."""
    return .5 if budget < 1e5 else .3 if budget < 2.5e6 else .15 if budget < 2e7 else .1


def worth(c):
    """Qualified views of one post, halfway between the typical and the average result (Lean v2's own choice)."""
    return c["usual"] * np.exp(c["mid"] + .25 * c["sigma"] ** 2) * c["fit"] * (UNCLEAR if c["age"] == "unclear" else 1) * c.get("lift", 1)


def _pick(v, p, budget, n):
    """Best total within the budget and the number of places: search a price on money, keep the best affordable set."""
    best, top = [], 0.
    for lam in np.r_[0, np.quantile(v / p, np.linspace(0, 1, 80))]:
        gain, got, left = v - lam * p, [], budget
        for i in np.argsort(-gain):
            if gain[i] < 0 or len(got) == n or left < p.min():
                break
            if p[i] <= left:
                got.append(i)
                left -= p[i]
        if v[got].sum() > top:
            best, top = got, v[got].sum()
    return best, top


def simulate(lines, k, seed=0, sims=SIMS):
    """Views in each imagined outcome. A creator's posts share some of their luck, and the whole campaign shares a good or bad month."""
    rng = np.random.default_rng(seed)
    shock = rng.choice(k["shock"], (sims, 1), p=k["shock_w"])
    draw = lambda n: rng.choice(k["miss"], (sims, n), p=k["miss_w"])
    mid, sig, use, posts = (np.array([c[x] for c in lines], float) for x in ("mid", "sigma", "usual", "posts"))
    first, out = draw(len(lines)), np.zeros((sims, len(lines)))
    for j in range(int(posts.max())):
        e = first if j == 0 else np.where(rng.random(first.shape) < SAME, first, draw(len(lines)))
        out += (posts > j) * REPEAT[j] * use * np.exp(np.clip(mid + sig * (e + shock), -4, np.log(20)))
    return out


def choose(cands, budget, must=(), top=1.):
    """Who to pay and for how many posts. must: creators the manager insists on. top: the client's own limit on one creator's share.
    Returns (lines, money left, why some is left)."""
    limit = min(share_cap(budget), top)
    cap = lambda c: min(limit, UNCLEAR_CAP if c["age"] == "unclear" else 1) * budget
    fixed = [c for c in cands if c["id"] in must]
    if sum(c["price"] for c in fixed) > budget:
        return [], budget, "must"
    pool = [c for c in cands if c["price"] <= budget and c["id"] not in must]
    if len(pool) >= SMALL:
        rate = np.array([c["price"] / worth(c) for c in pool])
        pool = [c for c, r in zip(pool, rate) if r <= DEAR * np.median(rate)]
    few = len(pool) + len(fixed) < SMALL
    c = pool if few and top == 1 else [x for x in pool if x["price"] <= cap(x)] or (pool if top == 1 else [])
    if not c and not fixed:
        return [], budget, "none"
    left, got = budget - sum(x["price"] for x in fixed), []
    if few:           # hardly any choice: steadiest first
        for x in sorted(c, key=lambda x: x["sigma"]):
            if x["price"] <= left:
                got.append(x)
                left -= x["price"]
    elif c:
        got = [c[i] for i in _pick(np.array([worth(x) for x in c]), np.array([x["price"] for x in c], float), left, max(slots(budget) - len(fixed), 0))[0]]
    lines = [x | {"posts": 1} for x in fixed + got]
    left = budget - sum(x["price"] for x in lines)
    if budget >= WAVES_FROM:
        steady = [x for x in lines if x["fit"] >= WAVE_FIT and x["sigma"] <= WAVE_SIGMA and x["age"] == "good"]
        for j in range(1, 4):
            for x in sorted(steady, key=lambda x: -worth(x) / x["price"]):
                if x["posts"] == j and x["price"] <= left and (j + 1) * x["price"] <= cap(x):
                    x["posts"] += 1
                    left -= x["price"]
        used = {x["id"] for x in lines}         # still money left: go past the usual roster size before leaving suitable creators out
        for x in sorted((x for x in c if x["id"] not in used), key=lambda x: -worth(x)):
            if len(lines) < MOST and x["price"] <= left:
                lines.append(x | {"posts": 1})
                left -= x["price"]
    return lines, left, "all" if len(lines) == len(c) + len(fixed) else "most" if len(lines) == MOST else "dear"


def plan(cands, budget, k, seed=0, sims=SIMS, must=(), top=1.):
    """k: Lean v2's misses and shared shocks. Returns lines, totals, unspent and notes."""
    lines, left, why = choose(cands, budget, must, top)
    if not lines:
        return dict(lines=[], spent=0, left=budget, why=why, notes=["The creators you asked for cost more than this budget." if why == "must" else "No creator who suits this product fits the budget."])
    return outcome(lines, budget, k, seed, sims) | {"why": why} | {"notes": notes(lines, budget, left, why)}


def outcome(lines, budget, k, seed=0, sims=SIMS):
    """What a fixed set of creators is likely to bring."""
    d = simulate(lines, k, seed, sims)
    total = d.sum(1)
    floor, low, mid, high = np.quantile(total, [k["floor_q"], .1, .5, .9])
    short = np.maximum(d.mean(0) - d[total <= floor].mean(0), 0)
    for i, x in enumerate(lines):
        x |= {"spend": x["price"] * x["posts"], "views": float(np.median(d[:, i])), "low": float(np.quantile(d[:, i], .1)), "risk": float(short[i] / max(short.sum(), 1e-9))}
    w, spent = np.array([x["fit"] for x in lines]), sum(x["spend"] for x in lines)
    return dict(lines=sorted(lines, key=lambda x: -x["spend"]), spent=float(spent), left=float(budget - spent), floor=float(floor), low=float(low), mid=float(mid), high=float(high),
                qualified=float((d.mean(0) * w).sum() / d.mean(0).sum()), totals=total)


def notes(lines, budget, left, why):
    out = []
    if len(lines) < SMALL:
        out.append("Small roster, so lower diversification: one weak video could sink the result. Treat the floor with care.")
    if left > .05 * budget:
        why = {"all": f"all {len(lines)} creators here who suit this product and give fair value are already in, and more posts would mostly reach the same people",
               "most": f"{MOST} creators is the most one campaign can manage, and those steady enough to repeat already have up to four posts"}.get(why, "every other suitable creator costs more than is left or than one creator should get")
        out.append(f"{rupees(left)} ({left / budget:.0%}) stays unspent: {why}.")
    return out
