"""What a client insists on. Rules only ever narrow the choice; none of them can loosen the Auditor's checks."""
import re

from .niches import NAMES as TOPICS

STEADY = .84        # the middle creator's swing in Lean v2, so this keeps the steadier half
NONE = {"share": None, "reserve": 0, "avoid": [], "steady": False, "proof": False, "client": ""}
_ALSO = {"technology": "tech", "photography": "photo", "makeup": "beauty", "gamer": "gaming", "gamers": "gaming", "vlog": "lifestyle", "vlogs": "lifestyle", "vloggers": "lifestyle", "finance": "money", "phone": "phones", "movie": "film", "movies": "film", "sport": "sports", "book": "books", "pet": "pets", "car": "cars"}


def clean(raw):
    raw = raw if isinstance(raw, dict) else {}
    number = lambda k, low, high: float(raw[k]) if type(raw.get(k)) in (int, float) and low <= raw[k] <= high else None
    avoid = raw.get("avoid") if isinstance(raw.get("avoid"), list) else []
    return {"share": number("share", .02, 1), "reserve": number("reserve", 0, .5) or 0, "avoid": sorted({t for t in avoid if isinstance(t, str) and t in TOPICS}),
            "steady": raw.get("steady") is True, "proof": raw.get("proof") is True, "client": re.sub(r"[^\w &.,'()-]", "", str(raw.get("client") or ""))[:60].strip()}


def read(text, now=NONE):
    """Rules said in plain words, added to the present ones. None when the text holds no rule."""
    t, new = text.lower().replace("’", "'"), {}
    if re.search(r"\b(?:remove|clear|drop|forget|no more)\b.*\brules\b", t):
        return NONE | {"client": now["client"]}
    named = re.findall(r"\b(?:no|avoid|without|exclude|skip|never use|don't use)\s+(?:any\s+)?(\w+)(?:\s+(?:and|or)\s+(\w+))?\s+(?:creators?|channels?|youtubers?|influencers?|content)\b", t)
    topics = {_ALSO.get(w, w) for pair in named for w in pair if w} & set(TOPICS)
    if topics:
        new["avoid"] = sorted({*now["avoid"], *topics})
    one = r"(?:nobody|no ?one|no (?:single |one )?creator|each|one creator|per creator|any(?:one| creator)|single creator)"
    cap = re.search(rf"{one}\D{{0,40}}?(\d{{1,2}})\s*(?:%|per ?cent)|(?:max(?:imum)?|at most|cap|limit)\D{{0,30}}?(\d{{1,2}})\s*(?:%|per ?cent)\D{{0,25}}{one}", t)
    if cap and int(cap[1] or cap[2]) >= 2:
        new["share"] = int(cap[1] or cap[2]) / 100
    back = re.search(r"\b(?:keep|hold|set|leave)\s+(?:back\s+|aside\s+)?(\d{1,2})\s*(?:%|per ?cent)(?:\s+(?:back|aside|in reserve|unspent|of))?", t)
    if back and re.search(r"back|aside|reserve|unspent", t) and int(back[1]) <= 50:
        new["reserve"] = int(back[1]) / 100
    if re.search(r"\b(?:only|just)\b.*\b(?:steady|reliable|consistent|predictable|safe)\b|\b(?:steady|reliable|consistent|predictable|safe)\b[^.]*\bonly\b", t):
        new["steady"] = True
    return now | new if new else None


def said(r):
    """The rules as short sentences."""
    return ([f"Nobody gets more than {r['share']:.0%} of the money"] if r["share"] else []) + ([f"{r['reserve']:.0%} of the budget is kept back"] if r["reserve"] else []) \
        + ([f"No {' or '.join(r['avoid'])} creators"] if r["avoid"] else []) + (["Steady performers only"] if r["steady"] else []) \
        + (["Every creator sends an audience report before being paid"] if r["proof"] else [])


def apply(r, keep):
    """(usable, left out by a rule with the reason). The limit on one creator is applied by the planner."""
    out, left = [], []
    for c in keep:
        banned = [t for t, _ in c["top"][:2] if t in r["avoid"]]          # whatever the screen calls them, so a banned subject is never on show
        if banned:
            left.append(c | {"why": f"the client wants no {banned[0]} creators"})
        elif r["steady"] and c["sigma"] > STEADY:
            left.append(c | {"why": "the client wants steady performers, and this creator's views swing widely"})
        else:
            out.append(c | {"proof": c["proof"] or r["proof"]})
    return out, left
