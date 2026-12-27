"""The manager's side of the table: keeps the brief, the client's rules, real quotes and changes, and turns them into one plan with its reasons.
Everything here is worked out in code. Money is held in rupees and shown in the currency of the brief."""
import re
from functools import lru_cache

import numpy as np

from . import brief, gates, goal, market, reader, roster, rules
from .audience import product_audience
from .language import CURRENCY, cash, new_budget, read_budget, read_money

MOST_MONEY, LIFT = 1e9, 1.25          # rupees; how much an Indian brief prefers a creator who often talks about India, once the subject fits
TOPICS = {"cameras": "photo", "computers": "tech", "makeup": "beauty", "skincare": "beauty"}          # Trend Scout's topics by subject, where the names differ
VIEWS = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(lakhs?|lacs?|l|crores?|cr|million|m|k)?\s+views\b", re.I)
_QUOTE = re.compile(r"\b(C\d{4})\b[\w\s']{0,24}?\b(?:wants?|quot(?:ed?|es|ing)|ask(?:s|ed|ing)?(?: for)?|charg(?:es?|ed|ing)|demand(?:s|ed|ing)?|offer(?:s|ed)?|says?|said|will do it|agreed|costs?|price is)\b(.*?)(?=\bC\d{4}\b|$)", re.I | re.S)
_SALES = re.compile(r"\bsales?\b|\borders?\b|revenue|conversion|\broi\b|installs?|sign.?ups?|break.?even", re.I)
CHEAPER = re.compile(r"\bcheaper\b|too (?:much|expensive|costly)|(?:spend|cost) less|save (?:some )?money|smaller budget", re.I)
NEW = {"goal": "", "budget": None, "cur": "₹", "product": None, "include": [], "exclude": [], "quotes": {}, "rules": rules.NONE, "approved": False, "seen": False, "asked": None}


def tally(x, cur="₹"):
    """Views, rounded down so a promise is never rounded up: lakh and crore for rupee briefs, thousands and millions for others."""
    if cur == "₹":
        return goal.views(x)
    return f"{int(x / 1e5) / 10:g} million" if x >= 1e6 else f"{int(x // 1000 * 1000):,}" if x >= 1000 else f"{int(x)}"


def money(text, cur):
    """(amount, currency) in a message. A bare small figure counts in the currency already in use."""
    n, c = read_money(text)
    if n is None and c is None and cur != "₹" and (m := re.search(r"(?<![\w.,])\d[\d,.]*\s*k?\b(?!\s*(?:%|creators?|views|posts?))", text, re.I)):
        n = read_money(cur + m[0])[0]
    return n, c or cur


# ---------- the brief ----------
def start(text):
    s = NEW | {"goal": text, "rules": rules.read(text) or rules.NONE}
    n, cur = read_money(VIEWS.sub("", text))
    s |= {"budget": n, "cur": cur or "₹"}
    return s if sure(s) or refused(s) else s | {"product": reader.read("goal", text)}


def about(s):
    b = _brief(s["goal"], s["product"])
    no = set(s["rules"]["avoid"])
    return b | {"want": {k: v for k, v in b["want"].items() if k not in no}, "avoid": b["avoid"] | no}


@lru_cache(256)
def _brief(text, product):
    return brief.read(text, market.data()[1], 1, product)


known = lambda s: bool(_brief(s["goal"], s["product"])["want"])


def refused(s):
    """(kind, reason) when the brief should not be planned, or None. A rupee budget means Indian law applies."""
    no = s["cur"] == "₹" and brief.banned(s["goal"])
    return ("banned", f"Indian law bans advertising {no}, and that covers creators too.") if no else _brief(s["goal"], s["product"])["refuse"]



sure = lambda s: _brief(s["goal"], s["product"])["product"] not in (None, "unlisted")      # a product on our list; anything else is a guess, so Gemini is asked, and the guess stands if it cannot help
rate = lambda s: CURRENCY[s["cur"]][0]
held_back = lambda s: s["budget"] * rate(s) * (1 - s["rules"]["reserve"])
round_to = lambda s, x: max(CURRENCY[s["cur"]][1], round(x / rate(s) / CURRENCY[s["cur"]][1]) * CURRENCY[s["cur"]][1]) * rate(s)


@lru_cache(64)
def _screened(text, product, cur, no, day):
    """Everyone that week, priced in steps of the brief's currency."""
    s = NEW | {"goal": text, "product": product, "cur": cur, "rules": rules.NONE | {"avoid": list(no)}}
    w = market.data()[0][day]
    b = about(s)
    if not b["want"]:
        return (), (), b
    keep, out = market.screen(b, w | {"price": [max(market.LEAST if cur == "₹" else 0, round_to(s, market.PRICE * u)) for u in w["usual"]]})
    extra = lambda c: c | {"india": bool(w["india"][c["row"]]), "jump": bool(w["jump"][c["row"]]), "lift": LIFT if cur == "₹" and w["india"][c["row"]] else 1}
    return tuple(map(extra, keep)), tuple(map(extra, out)), b


def people(s, day):
    """(may be paid, left out with a reason), after quotes and the client's rules."""
    keep, out, _ = _screened(s["goal"], s["product"], s["cur"], tuple(s["rules"]["avoid"]), day)
    said = lambda c: c | {"price": s["quotes"][c["id"]] * rate(s), "quoted": True} if c["id"] in s["quotes"] else c
    keep, barred = rules.apply(s["rules"], [said(c) for c in keep if c["id"] not in s["exclude"]])
    return keep, [said(c) for c in out] + barred + [c | {"why": "you took them out"} for c in keep_ids(_screened(s["goal"], s["product"], s["cur"], tuple(s["rules"]["avoid"]), day)[0], s["exclude"])]


keep_ids = lambda cands, ids: [c for c in cands if c["id"] in ids]


def make(s, day, sims=roster.SIMS, more=(), cands=None):
    """The plan for this state. more: creators to try on top of those already insisted on."""
    keep = people(s, day)[0] if cands is None else cands
    must = {c["id"] for c in keep} & {*s["include"], *more}
    return roster.plan(keep, held_back(s), market.data()[2], sims=sims, must=must, top=s["rules"]["share"] or 1.) if keep else dict(lines=[], spent=0., left=held_back(s), why="nobody", notes=[])


ids = lambda p: {x["id"] for x in p["lines"]}


def question(s):
    """The one thing worth asking now, with ready answers, or None."""
    if refused(s):
        return None
    if not known(s):
        return "product", "What are you selling, in a few plain words?", ["A skincare brand", "A smartphone", "An online course"]
    if not s["budget"]:
        return "budget", "What is the total budget?", ["₹3,00,000", "₹10,00,000", "₹50,00,000"]
    return None


def answered(s, text):
    if s["asked"] == "budget":
        n, cur = read_money(text)
        n = n or read_budget("₹" + text.strip())
        return s | {"budget": n, "cur": cur or s["cur"], "asked": None if n else "budget"}
    new = s | {"goal": f"{s['goal'].rstrip('. ')}. {text}"[:500]}
    if not s["budget"]:
        n, cur = read_money(text)
        new |= {"budget": n, "cur": cur or s["cur"]}
    return new if sure(new) or refused(new) else new | {"product": reader.read("goal", text)}


# ---------- changes ----------
def why_not(s, day, who, now):
    """(what to say, the plan with them in it or None)."""
    keep, out = people(s, day)
    cur, c = s["cur"], next((c for c in keep if c["id"] == who), None)
    if who in ids(now):
        return f"{who} is already in the plan.", None
    if not c:
        left = next((c for c in out if c["id"] == who), None)
        return (f"{who} is out because {left['why']}." if left else f"I have no forecast for {who} in this planning week."), None
    limit = min(roster.share_cap(held_back(s)), s["rules"]["share"] or 1, roster.UNCLEAR_CAP if c["age"] == "unclear" else 1) * held_back(s)
    if c["price"] > limit:
        return f"{who} costs {cash(c['price'], cur)}. At most {cash(limit, cur)} of this budget may go to them{', because their viewers’ age is unclear' if c['age'] == 'unclear' else ', so the plan never hangs on one person'}.", None
    t = make(s, day, more=[who])
    if not t["lines"]:
        return f"{who} does not fit in this budget next to the creators you asked for.", None
    more, safer = t["mid"] > now["mid"] * 1.005, t["floor"] > now["floor"] * 1.005
    return (f"With {who} the plan promises at least {tally(t['floor'], cur)} views instead of {tally(now['floor'], cur)}. " +
            ("Both numbers go up. I left them out because they suit this product less well than those I chose." if more and safer else "More likely views, but a weaker promise." if more else
             "A stronger promise, but fewer likely views." if safer else "The money works harder where it is.")), t


def fair_and_most(s, day, who, now):
    """(fair price, the most the plan would pay or None). Fair is what the same suitable views cost across the rest of the plan."""
    keep, _ = people(s, day)
    me, rest = next(x for x in now["lines"] if x["id"] == who), [x for x in now["lines"] if x["id"] != who] or now["lines"]
    fair = me["views"] * me["fit"] * sum(x["spend"] for x in rest) / max(sum(x["views"] * x["fit"] for x in rest), 1) / me["posts"]
    must = set(s["include"]) - {who}
    chosen = lambda x: who in {c["id"] for c in roster.choose([c | {"price": x} if c["id"] == who else c for c in keep], held_back(s), must, s["rules"]["share"] or 1.)[0]}
    if not chosen(me["price"]):
        return round_to(s, fair), None
    low, high = me["price"], held_back(s)
    for _ in range(9):
        mid = (low + high) / 2
        low, high = (mid, high) if chosen(mid) else (low, mid)
    step = CURRENCY[s["cur"]][1] * rate(s)
    most = max(low // step * step, me["price"])
    return min(round_to(s, fair), most), most


def read_quotes(text, s, day):
    """{creator: amount} from words like "C1156 wants 2.2 lakh". Unclear amounts are left out, never guessed."""
    if VIEWS.search(text):
        return {}
    out = {}
    for m in _QUOTE.finditer(text):
        n, cur = money(m[2], s["cur"])
        if n and cur == s["cur"]:
            out[m[1].upper()] = n
    return clean_quotes(out, s, day)


def scouted(b, day):
    """The most promising topic of the week among those closest to the product, or None when none is close."""
    fit = {t: b["want"].get(TOPICS.get(t, t), 0) for t in market.data()[0][day]["scout"]}
    best = max(fit.values())
    return next((t for t, v in fit.items() if v >= .75 * best), None) if best >= .5 else None


def clean_quotes(raw, s, day):
    have = set(market.data()[0][day]["id"])
    return {i: round(float(v), 2) for i, v in list(raw.items())[:60] if i in have and type(v) in (int, float) and 100 / rate(s) <= v <= MOST_MONEY / rate(s)} if isinstance(raw, dict) else {}


def quoted(s, day, got, now):
    """(new state, new plan, what to tell each creator)."""
    cur, said = s["cur"], []
    for i, n in got.items():
        price = n * rate(s)
        if i not in ids(now):
            said.append(f"Noted: {i} at {cash(price, cur)}.")
            continue
        fair, most = fair_and_most(s, day, i, now)
        said.append(f"You asked for {i}, so they stay at {cash(price, cur)}." if most is None else f"Walk away from {i} at {cash(price, cur)}. Above {cash(most, cur)} the money works harder elsewhere." if price > most else
                    f"Offer {i} {cash(fair, cur)}, a fair price for their views." if price > fair * 1.02 else f"Take {i} at {cash(price, cur)}. A fair price would be {cash(fair, cur)}.")
    new = s | {"quotes": {**s["quotes"], **got}}
    p = make(new, day)
    if p["lines"]:
        out, came = [i for i in got if i in ids(now) - ids(p)], [i for i in got if i in ids(p) - ids(now)]
        said.append((f"Without {' and '.join(out)}, the" if out else f"{' and '.join(came)} joined. The" if came else "The") + f" plan now promises at least {tally(p['floor'], cur)} views for {cash(p['spent'], cur)}.")
    return new, p, " ".join(said)


def budget_for(s, day, target):
    """The smallest round budget whose promise reaches the target, or None."""
    promise = lambda b: make(s | {"budget": b, "include": []}, day, 300).get("floor", 0)
    steps = [float(f"{x / rate(s):.2g}") for x in np.geomspace(2e4, 5e7, 16)]
    first = next((i for i, b in enumerate(steps) if promise(b) >= target), None)
    if first is None:
        return None
    low, high = steps[first - 1] if first else 0, steps[first]
    for _ in range(4):
        mid = float(f"{(low + high) / 2:.3g}")
        low, high = (low, mid) if promise(mid) >= target else (mid, high)
    return next((b for b in (high, *steps[first:]) if make(s | {"budget": b, "include": []}, day).get("floor", 0) >= target), None)


def tell(s, p, before=None):
    """The answer the manager reads first."""
    cur = s["cur"]
    if not p["lines"]:
        return "The creators you asked for cost more than this budget." if p["why"] == "must" else "No creator here suits this product at this budget, so I would not spend the money."
    n = len(p["lines"])
    t = [f"{cash(p['spent'], cur)} on {n} creator{'s' * (n > 1)}, for at least {tally(p['floor'], cur)} views. Most likely {tally(p['mid'], cur)}."]
    return " ".join(t + [x for x in (kept(s, p),) if x])


def kept(s, p):
    """One calm sentence on money handed back, or nothing."""
    cur, B, n = s["cur"], s["budget"] * rate(s), len(p["lines"])
    back, rest = B - held_back(s), held_back(s) - p["spent"]
    out = [f"{cash(back, cur)} is kept back, as you asked."] if back > 0 else []
    if p["lines"] and rest > .05 * held_back(s):
        out.append(f"{cash(rest, cur)} stays with you: " + {"all": f"only {n} creators here suit this product at a fair price, and paying them more would not buy more people.",
                   "most": f"{n} creators is the most one campaign can manage well."}.get(p["why"], "every other suitable creator costs more than is left."))
    return " ".join(out)


def follow_up(s, day, text, now, terms):
    """(state, plan, reply, plan before or None, trial plan or None). Our own reader first, Gemini only for what it cannot place."""
    cur, same = s["cur"], lambda said: (s, now, said, None, None)
    def change(new, said=None):
        if no := refused(new):
            return same(no[1] + " I kept the last plan.")
        p = make(new, day)
        if not p["lines"]:
            return same(tell(new, p) + " I kept the last plan.")
        return new, p, said or tell(new, p), now, None
    text = _ONE.sub(lambda m: max(now["lines"], key=lambda x: x["risk" if m[1].lower() == "riskiest" else "spend"])["id"], text)
    if got := rules.read(text, s["rules"]):
        return change(s | {"rules": got})
    if got := read_quotes(text, s, day):
        new, p, said = quoted(s, day, got, now)
        return (new, p, said, now, None) if p["lines"] else same("At that price no plan is left, so I kept the last one.")
    if (topic := gates.asked(text)) and money(text, cur)[0] is None and (named := {x.upper() for x in re.findall(r"\bC\d{3,4}\b", text, re.I)}) <= ids(now) and len(named) < 2:
        return same(terms(topic, next(iter(named), None)))
    if not re.search(r"\bC\d{4}\b", text, re.I) and money(text, cur)[0] is None and (said := plainly(s, day, text, now, terms)):
        return same(said)
    if m := VIEWS.search(text):
        target = float(m[1].replace(",", "")) * {"l": 1e5, "c": 1e7, "m": 1e6, "k": 1e3}.get((m[2] or " ")[0].lower(), 1)
        need = budget_for(s, day, target)
        return same(f"To promise at least {tally(target, cur)} views, set the budget to {cash(need * rate(s), cur)}." if need else f"No budget here can promise {tally(target, cur)} views for this product.")
    kind, who = goal.intent(text)
    who = who if isinstance(who, list) else []
    one = who[0] if len(set(who)) == 1 else None
    if one in ids(now) and re.search(r"how much|negotiat|walk.?away|worth|most i|max", text, re.I):
        fair, most = fair_and_most(s, day, one, now)
        return same(f"A fair price for {one} is about {cash(fair, cur)}. Above {cash(most, cur)} I would leave them out." if most else f"You asked for {one}, so I keep them. A fair price is about {cash(fair, cur)}.")
    if not who:
        n = new_budget(text, s["budget"], lambda t: money(t, cur)[0])
        if n and not _SALES.search(text):
            unit = money(text, cur)[1]
            return change(s | {"budget": min(n, MOST_MONEY / CURRENCY[unit][0]), "cur": unit, "quotes": s["quotes"] if unit == cur else {}}) if n * CURRENCY[unit][0] >= market.LEAST else same("That budget is too small to pay anyone.")
        if _SALES.search(text):
            return same("I forecast views, not sales. Put your profit per sale into “Break even” and I will show how many sales would pay for the plan.")
        if CHEAPER.search(text):
            kind = "cheaper"
    if kind == "unknown":
        got = reader.read("follow_up", text, facts(s, now))
        if got:
            kind = got[0] if got[0] in ("risk", "approve", "cheaper", "why", "payment") or one else "question" if got[1] else "unknown"
            if kind == "question" and got[1]:
                return same(got[1])
    if kind == "payment":
        return same(terms("pay", None))
    if kind == "cheaper":
        return change(s | {"budget": float(f"{s['budget'] * .75:.2g}")})
    if kind == "why_not" and one:
        said, t = why_not(s, day, one, now)
        return s, now, said, None, t
    if kind in ("drop", "keep") and who:
        if kind == "keep":
            for i in who:
                if i not in ids(now) and why_not(s | {"exclude": [x for x in s["exclude"] if x not in who]}, day, i, now)[1] is None:
                    return same(why_not(s | {"exclude": [x for x in s["exclude"] if x not in who]}, day, i, now)[0])
        a, b = ("include", "exclude") if kind == "keep" else ("exclude", "include")
        return change(s | {a: sorted({*s[a], *who})[:20], b: [i for i in s[b] if i not in who]})
    if kind == "approve":
        return same("Press Approve when you are ready. Nothing is paid or sent from here.")
    if kind == "risk":
        r = max(now["lines"], key=lambda x: x["risk"])
        return same(f"{r['id']} is the most likely reason to fall short: {r['risk']:.0%} of the risk sits there. Hold me to {tally(now['floor'], cur)} views, not the likely number.")
    if kind == "why":
        x = next((x for x in now["lines"] if x["id"] == one), None)
        if one and not x:
            said, t = why_not(s, day, one, now)
            return s, now, said, None, t
        x = x or now["lines"][0]
        return same(f"{x['id']} makes videos about {spoken(x['top'])}, which suits this product. {cash(x['spend'], cur)} should bring about {tally(x['views'], cur)} views.")
    return same("I’m not sure what you want changed, so I changed nothing. Do you want a different budget, a creator in or out, or the reasons behind the plan?")


def stopped(s, keep, out):
    """Creators the forecast would have paid and the Auditor refused."""
    pad = [c | {"age": "good"} for c in out if c["audit"]]
    gone = {c["id"]: c["why"] for c in pad}
    return [x | {"why": gone[x["id"]]} for x in (roster.choose(keep + pad, held_back(s), set(s["include"]), s["rules"]["share"] or 1.)[0] if pad else []) if x["id"] in gone]


_ONE = re.compile(r"\b(?:the |your |my )?(most expensive|priciest|costliest|highest.paid|riskiest) (?:one|creator|person|name)\b", re.I)
_PLAIN = (("gave up", r"\bg[ia]v(?:e|en|ing) (?:\w+ )?up\b|trade.?offs?\b|sacrific"), ("people", r"\bunique\b|(?:same|different) (?:people|persons?|viewers?)|overlap|counted twice|double.?count"),
          ("agents", r"\bagents?\b|disagree|\bauditor\b|influencer intel|trend scout"), ("prices", r"\b(?:trust|real|accurate|simulated|made.up|come from)\b.*\bprices?\b|\bprices?\b.*\b(?:real|accurate|simulated|made.up|come from)\b"),
          ("age", r"\b(?:data|numbers|figures)\b.*\b(?:current|recent|old|live|up.to.date|real.time|fresh|from)\b|how (?:old|recent|current) (?:is|are)"), ("refund", r"money back|refund"))


def plainly(s, day, text, now, terms):
    """Questions every manager asks, answered in code from this plan, so they never depend on Gemini."""
    cur, topic = s["cur"], next((k for k, r in _PLAIN if re.search(r, text, re.I)), None)
    if topic == "refund":
        return terms("miss", None)
    if topic == "people":
        return "These are views, not different people. Someone who watches two of these creators counts twice, and public data does not show how often that happens."
    if topic == "age":
        return "No, they are real YouTube posts from 2019. The method carries over, but it must learn from today’s posts before real money moves. “Your own shortlist” takes a creator’s current views."
    if topic == "prices":
        n = sum(bool(x.get("quoted")) for x in now["lines"])
        return f"{n} of {len(now['lines'])} prices are quotes you entered. The rest are simulated from each creator’s usual views." if n else f"Not yet. Every price here is simulated from a creator’s usual views. Tell me a real one, like “{now['lines'][0]['id']} wants” and the amount, and I will plan again."
    keep, out = people(s, day) if topic else ((), ())
    if topic == "agents":
        no = stopped(s, keep, out)
        return (f"Influencer Intel’s forecasts wanted {', '.join(x['id'] for x in no[:3])}{' and others' if len(no) > 3 else ''}, worth {cash(sum(x['price'] * x['posts'] for x in no), cur)}. The Campaign Auditor refused: {no[0]['why']}. The Auditor wins, because it may refuse but never raise a forecast." if no else
                "They agree on this plan. Influencer Intel’s forecasts chose the creators, and the Campaign Auditor refused none of them. Trend Scout only suggests the topic.")
    if topic == "gave up":
        near = max((c for c in keep if c["id"] not in ids(now) and c["price"] <= roster.share_cap(held_back(s)) * held_back(s)), key=roster.worth, default=None)
        return f"The closest creator I left out is {near['id']}. {why_not(s, day, near['id'], now)[0]}" if near else "Nobody suitable: every creator who fits this product and budget is in the plan."
    return None


spoken = lambda top: " and ".join(n.replace("diy", "DIY") for n, _ in top[:2]) or "several subjects"


def facts(s, p):
    """All the model may use to word an answer."""
    cur = s["cur"]
    return "\n".join([f"Brief: {s['goal']}", f"Budget {cash(s['budget'] * rate(s), cur)}, spent {cash(p['spent'], cur)}, unspent {cash(s['budget'] * rate(s) - p['spent'], cur)}.", f"Promise: at least {tally(p['floor'], cur)} views. Most likely {tally(p['mid'], cur)}.",
                      f"{len(p['lines'])} creators.", *(f"{x['id']}: videos about {spoken(x['top'])}, paid {cash(x['spend'], cur)}, likely {tally(x['views'], cur)} views." for x in p["lines"][:12]),
                      "A quarter is paid up front. The rest is released after the ad label and the views are checked, so a post that never goes live never gets the rest.", "Prices are simulated until the manager enters real quotes.", "Forecasts are of views only. Data: YouTube, 2019."])


# ---------- a manager's own shortlist ----------
SPONSORED = -.15          # the middle gap between a creator's sponsored and ordinary videos in our YouTube data


@lru_cache(1)
def swings():
    """Lean v2's middle swing for each subject."""
    d = {}
    for w in market.data()[0].values():
        for p, x in zip(w["prof"], w["sigma"]):
            d.setdefault(brief.NAMES[p.argmax()], []).append(x)
    return {k: round(float(np.median(v)), 2) for k, v in d.items()}


def shortlist(rows, cur, budget=None):
    """A plan from the manager's own list: quote and recent views for each creator. Returns (plan, how many asked too much)."""
    c = []
    for i, r in enumerate(rows[:roster.MOST] if isinstance(rows, list) else []):
        seen = [float(v) for v in (r.get("views") if isinstance(r, dict) and isinstance(r.get("views"), list) else [])[:50] if type(v) in (int, float) and 1 <= v <= 1e10]
        quote = r.get("quote") if isinstance(r, dict) else None
        if not seen or type(quote) not in (int, float) or not 1 <= quote <= MOST_MONEY / CURRENCY[cur][0]:
            continue
        subject = r.get("subject") if r.get("subject") in brief.NAMES else "lifestyle"
        own = float(np.std(np.log(seen))) if len(seen) >= 5 else 0
        c.append({"id": f"S{i + 1}", "usual": float(np.median(seen)), "mid": SPONSORED, "sigma": max(swings()[subject], own), "price": quote * CURRENCY[cur][0], "fit": 1., "age": "good", "top": [(subject, 1.)], "quoted": True, "proof": "own", "jump": False, "india": False})
    if not c:
        return None
    k, total = market.data()[2], sum(x["price"] for x in c)
    B = budget * CURRENCY[cur][0] if budget else total
    each = [x["price"] / x["usual"] for x in c]
    for x, e in zip(c, each):
        x["times"] = round(e / float(np.median(each)), 1)
    p = roster.outcome([x | {"posts": 1} for x in c], total, k) | {"why": "all"} if B >= total else roster.plan(c, B, k)
    return p | {"budget": B, "all": c}
