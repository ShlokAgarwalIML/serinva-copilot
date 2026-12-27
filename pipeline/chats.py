"""Test 9: 200 simulated chats on real demo creators. Is every goal and follow-up understood, and is any figure not from the planner?"""
import itertools
import json
import random
import re

import numpy as np
import pandas as pd

from app.audience import labels
from .talk_v1 import answer, intent, make, question, read_goal, tell, turn, usable, views, worded, _figures
from app.language import rupees

from .config import DATA, ROOT
from .evaluate import PRICES, candidates
from .pool import DATES

GOALS = [("Launch our new sunscreen to college students with {b}", "students", "beauty"), ("We have {b} to promote gaming headphones to teens", "teens", "tech"),
         ("Get people talking about our health insurance, budget {b}", "adults", "money"), ("{b} for a premium whisky brand", "adults_only", "food"),
         ("Promote a new smartphone, {b}", "everyone", "tech"), ("Spend {b} on our masala tea", "everyone", "food"),
         ("I want more sales for our kurta line. {b}", "everyone", "fashion"), ("help me with {b} for baby diapers for new parents", "adults", "parenting"),
         ("{b} to spend on a dating app", "adults_only", "tech"), ("make our protein powder famous, we've got {b}", "everyone", "fitness")]
BUDGETS = [("₹10,00,000", 1e6), ("10 lakh", 1e6), ("Rs 5,00,000", 5e5), ("₹25 lakhs", 2.5e6), ("INR 300000", 3e5)]
ASKS = [("Why not {w}?", "why_not"), ("how come {w} isn't in? why didn't you pick them", "why_not"), ("Cut the budget to ₹6,00,000", "budget"), ("actually we only have 4 lakh now", "budget"),
        ("drop {p}", "drop"), ("I don't want {p} in this", "drop"), ("please include {w}", "keep"), ("what could go wrong?", "risk"), ("are you sure about this", "risk"),
        ("why {p}?", "why"), ("explain the reason for this plan", "why"), ("looks good, approve", "approve"), ("don't approve yet", "unknown"), ("what's the weather", "unknown")]


def demo(date=DATES[2], rule="price follows usual views"):
    m, o, L = pd.read_pickle(DATA / "model.pkl"), pd.read_parquet(DATA / "pool.parquet").set_index("ch").alias, labels()
    d = pd.read_parquet(DATA / "plans.parquet")
    d = d[(d.cut == date) & d.ch.isin(o.index) & d.subs.notna()].reset_index(drop=True)
    return [c | {"id": o[c["id"]]} | {k: L[o[c["id"]]][k] for k in ("topic", "flag", "signs")} for c in candidates(d, m.predict(d), PRICES[rule])], m.noise_


def truth(s, p, c):
    """Every figure the planner itself produced, worked out here again rather than taken from the reply."""
    v = [p.mid, p.floor, p.spent, s["budget"], *(x for q in p.lines for x in (q["mid"], q["spend"]))]
    return {round(x, 4) for x in _figures(*(views(x) for x in v), *(rupees(x) for x in v), rupees(s["budget"] - p.spent), str(len(p.lines)))}


def main():
    c, noise = demo()
    rng, bad, wrong, asked, short, n, blocked, tries = random.Random(3), [], [], 0, 0, 0, 0, 0
    for (g, group, topic), (b, amount), k in itertools.islice(itertools.product(GOALS, BUDGETS, range(4)), 200):
        s = read_goal(g.format(b=b))
        wrong += [g] if (s["group"], s["budget"]) != (group, amount) or topic not in (s["topics"] or ()) else []
        q = question(s, c, noise)
        if q:
            asked += 1
            s = answer(s, q[0], rng.choice(["students", "working adults", "everyone"]))
        p = make(s, c, noise)
        said, facts = [tell(s, p, c)], truth(s, p, c)
        short += not p.lines
        for ask, want in rng.sample(ASKS, 3) if p.lines else []:
            text = ask.format(w=rng.choice(c)["id"], p=rng.choice(p.lines)["id"])
            wrong += [text] if intent(text)[0] != want else []
            before = p
            s, p, r = turn(s, text, c, p, noise)
            facts |= truth(s, before, c) | truth(s, p, c)
            w = re.search(r"C\d{3}", text)
            if want == "why_not" and "instead of" in r:
                from app.planner import why_not
                facts |= truth(s, why_not(usable(s, c)[0], s["budget"], noise, w[0], p)[1], c)
            said.append(r)
        for r in said:
            n += 1
            have = {round(x, 4) for x in _figures(re.sub(r"C\d{3}", "", r))}
            bad += [r] if have - facts else []
            fake = r + rng.choice([" That is a 37% lift.", " Expect double the sales.", " Reach is 9.9 crore.", " C999 is better."])
            tries += 1
            blocked += worded(r, fake) == r
    out = {"chats": 200, "replies": n, "replies with a figure the planner did not produce": len(bad), "misread, on phrases the reader was written with": len(wrong),
           "chats where a question was asked": asked, "chats with no possible plan": short, "invented additions blocked": f"{blocked} of {tries}"}
    (ROOT / "results" / "chats.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1), "\n", bad[:4], sorted(set(wrong))[:8])
    s = read_goal(GOALS[0][0].format(b="₹10,00,000"))
    p = make(s, c, noise)
    print(tell(s, p, c), [q["id"] for q in p.lines])
    for t in ("Why not C202?", "Why not C029?", "Cut the budget to ₹6,00,000", "what could go wrong?", "approve"):
        s, p, r = turn(s, t, c, p, noise)
        print(">", t, "\n ", r)


if __name__ == "__main__":
    main()
