"""Who probably watches a creator, judged only from what they post, and whether that suits the product.

YouTube does not publish viewers' ages, so this gives signs with reasons, never percentages of an audience.
Creators in the demo carry a label from a language model that read their titles (data/labels.txt). Anyone else falls back to word
lists, which leave about 83% unclear.
"""
import re
from pathlib import Path

SIGNS = {
    "young": r"roblox|minecraft|fortnite|\bslime\b|\btoys?\b|for kids|nursery rhyme|cartoon|\blego\b|surprise egg|lol dolls?|barbie"
             r"|back to school|(?<!old )(?<!old-)\bschool\b|homework|\bteens?\b|teenage|musical\.?ly|squish(?:y|ies)|class (?:6|7|8|9|10|11|12)\b",
    "students": r"college|university|\bdorm\b|\bcampus\b|hostel life|internship|first job|freshman|semester|\bupsc\b|\bcat exam",
    "adults": r"mortgage|retire(?:ment)?\b|\bwine\b|whisk[e]?y|cocktail|\bmy (?:husband|wife|kids|son|daughter)\b|pregnan|parenting|toddler"
              r"|\btax(?:es)?\b|invest(?:ing|ment)|real estate|career|menopause|over [45]0\b|anti.?ag(?:e|ing)|small business|home renovation"}
_RE = {k: re.compile(v, re.I) for k, v in SIGNS.items()}
CLEAR = .05          # share of recent titles that must carry a sign
MIN_TITLES = 20
SUITS = {"teens": {"young"}, "students": {"students", "young"}, "adults": {"adults", "students"}, "adults_only": {"adults"}}
CLASH = {"teens": {"adults", "kids"}, "students": {"kids"}, "adults": {"young", "kids"}, "adults_only": {"young", "kids"}}
READ_AS = {"K": "kids", "T": "young", "Y": "students", "A": "adults"}
UNSURE_CAP = .15     # an unclear audience gets at most this share of the budget

_ADULTS_ONLY = re.compile(r"alcohol|whisk[e]?y|\bbeer\b|\bwine\b|\brum\b|vodka|\bgin\b|cigar|tobacco|vap(?:e|ing)|\bbetting\b|gambl|casino|rummy"
                          r"|condom|sexual|lingerie|dating app|adults? only|adult products?|18\s?\+|\bloans?\b|credit cards?", re.I)
_LEGAL = re.compile(r"alcohol|whisk[e]?y|\bbeer\b|\bwine\b|\brum\b|vodka|\bgin\b|cigar|tobacco|vap(?:e|ing)|\bbetting\b|gambl|casino|rummy", re.I)
_GROUPS = (("teens", r"teen(?:s|agers?)?\b|school (?:kids|students|children)|school (?:bags?|shoes|uniforms?)"), ("students", r"college|\buni\b|university|students?\b|gen ?z|young (?:adults?|people|crowd)"),
           ("adults", r"parents?\b|mothers?\b|m[uo]ms?\b|professionals?\b|working (?:women|men)|homeowners?|insurance|over [345]0"))


def product_audience(goal):
    """(group, needs a legal check). 'everyone' when nothing in the goal narrows it."""
    if _ADULTS_ONLY.search(goal):
        return "adults_only", bool(_LEGAL.search(goal))
    return next((g for g, r in _GROUPS if re.search(r, goal, re.I)), "everyone"), False


def signs(titles, category=""):
    """Signs found in a creator's recent titles, as {group: share of titles}. Gaming alone is only a weak lean."""
    n = len(titles)
    found = {k: sum(bool(r.search(t)) for t in titles) / n for k, r in _RE.items()} if n >= MIN_TITLES else {}
    if category == "Gaming":
        found.pop("adults", None)      # pregnant Sims characters are not a parenting channel
    return {"n": n, "found": {k: v for k, v in found.items() if v >= CLEAR}, "gaming": category == "Gaming"}


def labels(path=Path(__file__).parent / "data" / "labels.txt"):
    """{alias: dict(viewers, topic, flag, signs)} from the titles a language model read."""
    out = {}
    for item in ";".join(x for x in path.read_text().splitlines() if not x.startswith("#")).split(";"):
        alias, who, topic, *flag = item.split()
        out[alias] = dict(viewers=who, topic=topic, flag=flag[0] if flag else "",
                          signs={"n": MIN_TITLES, "found": {READ_AS[who]: 1.0} if who in READ_AS else {}, "gaming": topic == "gaming"})
    return out


def fit(group, s):
    """(verdict, reason). Verdicts: good, unclear, poor."""
    f = s["found"]
    if group == "everyone":
        return "good", "the product suits all ages"
    clash = {k: v for k, v in f.items() if k in CLASH[group]}
    match = {k: v for k, v in f.items() if k in SUITS[group]}
    if clash and (group == "adults_only" or sum(clash.values()) > sum(match.values())):
        return "poor", f"videos point to a mostly {'older' if 'adults' in clash else 'young'} audience"
    if match:
        return "good", "videos point to the right age group"
    if group == "teens" and s["gaming"]:
        return "good", "gaming videos, which often draw teenagers"
    return "unclear", "not enough to go on" if s["n"] < MIN_TITLES else "videos give no clear sign of age"


def suit(cands, group):
    """Applies the audience check to planner candidates carrying `signs`. Returns (usable, left out)."""
    keep, out = [], []
    for c in cands:
        verdict, why = fit(group, c["signs"])
        c = c | {"fit": verdict, "fit_why": why}
        if verdict == "poor":
            out.append(c)
            continue
        if verdict == "unclear":
            c["cap"] = min(c.get("cap", 1.0), UNSURE_CAP)
        # adults-only money waits for the creator's own audience report, however good the signs look
        c["proof_first"] = group == "adults_only" or verdict == "unclear"
        keep.append(c)
    return keep, out
