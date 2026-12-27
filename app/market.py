"""The creators the live site may use, and the one door from a brief to a roster. Numbers come from Lean v2, worked out in advance."""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import brief, roster
from .audience import fit as age_fit

HERE = Path(__file__).resolve().parent / "data"
PRICE, LEAST, STEP = .5, 2000, 500          # rupees per usual view and the lowest fee: simulated until real quotes arrive
SIGNS = {"K": "kids", "T": "young", "Y": "students", "A": "adults"}
FLAGS = ("", "this is a news, company or campaign channel", "their subject needs a person's decision first")


@lru_cache(1)
def data():
    weeks, z = json.loads((HERE / "pool.json").read_text()), np.load(HERE / "topics.npz")
    words = {"at": {w: i for i, w in enumerate(z["words"].tolist())}, "vec": z["wvec"].astype("f4"), "coef": z["coef"], "bias": z["bias"]}
    k = {"miss": z["miss"].astype(float), "miss_w": None, "shock": z["shock"].astype(float), "shock_w": z["shock_w"] / z["shock_w"].astype(float).sum(), "floor_q": float(z["floor_q"])}
    at, out = 0, {}
    for w in weeks:
        n = len(w["id"])
        out[w["day"]] = w | {"prof": z["prof"][at:at + n] / 200, "vecs": z["vec"][at:at + n].astype("f4")}
        at += n
    return out, words, k


def screen(b, w):
    """Every creator of the week, as (usable, left out with a reason). w holds columns: id, usual, mid, sigma, age, teen, flag, prof, vecs."""
    score, why = brief.fit(b, w["prof"], w["vecs"])
    keep, out = [], []
    for i, who in enumerate(w["id"]):
        a = w["age"][i]
        verdict, said = age_fit(b["group"], {"n": 100, "found": {SIGNS[a]: 1.} if a in SIGNS else {}, "gaming": False})
        on_topic = not why[i]
        if b["group"] == "adults_only" and w["teen"][i] and verdict != "poor":
            verdict, said = "poor", "too likely to have viewers under 18"
        if b["group"] == "adults_only" and a == "Y" and verdict == "unclear":
            verdict, said = "good", "videos point to viewers of 18 to 24"
        if not why[i] and w["flag"][i]:
            why[i] = FLAGS[w["flag"][i]]
        if not why[i] and verdict == "poor":
            why[i] = said
        c = {"id": who, "fit": float(score[i]), "why": why[i], "age": verdict, "usual": w["usual"][i], "mid": w["mid"][i], "sigma": w["sigma"][i],
             "price": w["price"][i] if "price" in w else max(LEAST, round(PRICE * w["usual"][i] / STEP) * STEP), "top": top(w["prof"][i]), "row": i, "audit": on_topic and bool(why[i]),
             # for adults-only products everyone proves their viewers' ages in YouTube Studio before being paid, as does anyone we cannot place
             "proof": b["group"] == "adults_only" or verdict == "unclear"}
        (out if c["why"] else keep).append(c)
    return keep, out


def top(p):
    o = np.argsort(-p)[:3]
    return [(brief.NAMES[i], round(float(p[i]), 2)) for i in o if p[i] >= .1]


def answer(text, week, budget=None, sims=roster.SIMS):
    """The whole decision for a brief: a roster, a question, or an honest no."""
    weeks, words, k = data()
    b = brief.read(text, words, budget)
    if b["refuse"]:
        return b | {"status": "refused", "said": b["refuse"][1], "left": b["budget"]}
    if not b["want"]:
        return b | {"status": "ask", "said": "I do not recognise this product. What is it, and who buys it?"}
    if not b["budget"]:
        return b | {"status": "ask", "said": "What is the total budget, in rupees?"}
    keep, out = screen(b, weeks[week])
    if not keep:
        return b | {"status": "refused", "said": "No creator here makes videos that suit this product, so I would not spend the money.", "left": b["budget"]}
    r = roster.plan(keep, b["budget"], k, sims=sims)
    return b | r | {"status": "plan" if r["lines"] else "refused", "said": " ".join(r["notes"]), "suitable": len(keep), "looked_at": len(keep) + len(out)}
