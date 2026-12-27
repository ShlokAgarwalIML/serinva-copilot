"""The one planner used by the tests and the live site.

A candidate is a dict: id, usual (views), mid, mean, width (log ratios to usual; width = half the 80% range), price (rupees, simulated),
trend (>= 0, Trend Scout), cap (share of the budget allowed, Campaign Auditor), haircut (>= 0, Campaign Auditor).
"""
from dataclasses import dataclass, field

import numpy as np

MAX_CREATORS = 10
SIMS = 2000
FLOOR = .05          # aims for 95% so that about 90% hold: picking winners and shared bad months cost the rest
MOVES = .20          # a question is worth asking if at least this share of the money moves


@dataclass
class Plan:
    budget: float
    lines: list = field(default_factory=list)   # dicts: id, spend, floor, mid, share_of_risk
    spent: float = 0
    floor: float = 0
    mid: float = 0
    high: float = 0
    note: str = ""

    @property
    def ids(self):
        return {x["id"] for x in self.lines}


def expected(c):
    """Score used to choose creators: halfway between the typical and the average result, which picked best on 2018
    campaigns. Trend may lift it, an audit doubt may only lower it."""
    return c["usual"] * np.exp((c["mean"] + c["mid"]) / 2 + max(c.get("trend", 0), 0) - max(c.get("haircut", 0), 0))


def _pick(cands, budget, slots):
    """Best total views within the budget: search a price on money, keep the best affordable set."""
    v, p = np.array([expected(c) for c in cands]), np.array([c["price"] for c in cands])
    best, top = [], 0.0
    ratio, cheapest = v / p, p.min()
    for lam in np.r_[0, np.quantile(ratio, np.linspace(0, 1, 80))]:
        gain, chosen, left = v - lam * p, [], budget
        for i in np.argsort(-gain):
            if gain[i] < 0 or len(chosen) == slots or left < cheapest:
                break
            if p[i] <= left:
                chosen.append(i)
                left -= p[i]
        if v[chosen].sum() > top:
            best, top = chosen, v[chosen].sum()
    return [cands[i] for i in best]


def plan(cands, budget, noise, include=(), exclude=(), seed=0):
    """noise = (misses in units of width, weights) from ads the model had not seen."""
    include, exclude = set(include), set(exclude)
    pool = [c for c in cands if c["id"] not in exclude and c["price"] > 0]
    fixed = [c for c in pool if c["id"] in include]
    cost = sum(c["price"] for c in fixed)
    if cost > budget:
        return Plan(budget, note="must_haves_cost_more_than_budget")
    free = [c for c in pool if c["id"] not in include and c["price"] <= c.get("cap", 1.0) * budget]
    chosen = fixed + (_pick(free, budget - cost, MAX_CREATORS - len(fixed)) if free else [])
    if not chosen:
        return Plan(budget, note="budget_too_small" if pool else "no_candidates")
    # the floor ignores trends on purpose: a hoped-for trend is not a promise
    base = np.array([c["usual"] * np.exp(c["mid"] - max(c.get("haircut", 0), 0)) for c in chosen])
    lift = np.array([np.exp(max(c.get("trend", 0), 0)) for c in chosen])
    rng = np.random.default_rng(seed)
    width = np.array([c["width"] for c in chosen])
    draws = base * np.exp(np.clip(width * rng.choice(noise[0], (SIMS, len(chosen)), p=noise[1]), -3, 3))
    total = draws.sum(1)
    floor, high = np.quantile(total, [FLOOR, .9])
    low = draws[total <= floor].mean(0)          # who is letting us down when things go badly
    miss = np.maximum(draws.mean(0) - low, 0)
    lines = [dict(id=c["id"], spend=c["price"], floor=float(np.quantile(draws[:, i], .1)),
                  mid=float(np.median(draws[:, i]) * lift[i]), share_of_risk=float(miss[i] / max(miss.sum(), 1e-9)))
             for i, c in enumerate(chosen)]
    lines.sort(key=lambda x: -x["spend"])
    hoped = (draws * lift).sum(1)
    return Plan(budget, lines, float(sum(x["spend"] for x in lines)), float(floor), float(np.median(hoped)),
                float(max(np.quantile(hoped, .9), high)))


def moved(a, b):
    """Share of the money that goes somewhere else between two plans."""
    x, y = ({q["id"]: q["spend"] for q in p.lines} for p in (a, b))
    return sum(abs(x.get(i, 0) - y.get(i, 0)) for i in x.keys() | y.keys()) / 2 / max(a.spent, b.spent, 1)


def ask_needed(plans):
    return any(moved(plans[0], p) >= MOVES for p in plans[1:])


def why_not(cands, budget, noise, who, current):
    """Put a creator in and show what it costs. Returns (status, plan with them in it)."""
    if who in current.ids:
        return "already_in", current
    if all(c["id"] != who for c in cands):
        return "unknown", current
    p = plan(cands, budget, noise, include=[who])
    return ("too_expensive", current) if not p.lines else ("compared", p)


def lean(delivered):
    """Shares of the later money, given each creator's first result as a multiple of what was forecast as usual."""
    w = np.minimum(np.maximum(delivered, 0), 3) ** .5
    return w / w.sum() if w.sum() else np.full(len(w), 1 / len(w))
