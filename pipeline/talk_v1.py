"""Version 1 of the conversation, kept only so pipeline/chats.py can be run again. The app uses app/desk.py.
The conversation: reads a goal or a change in plain words, asks one question only if the answer moves the money, and explains
the plan using figures the planner computed. A model's wording is used only if every figure checks out.
shortcut: this keyword reader understood 39 of 80 phrasings it had not seen, so it is only the backup; a language model must do the reading."""
import re

from app.audience import product_audience, suit
from app.language import check_numbers, read_budget, rupees
from app.planner import MAX_CREATORS, ask_needed, expected, plan, why_not

ALL = None
PRODUCTS = (  # what is sold, where it belongs, suits all ages
    (r"phone|laptop|earbud|smart ?watch|gadget|charger|power ?bank|\bapps?\b|software|\btv\b|camera", {"tech", "photo", "gaming"}, False),
    (r"\bgam(?:e|es|ing)\b|console|esports", {"gaming", "entertainment"}, False),
    (r"shampoo|hair", {"hair", "beauty"}, False),
    (r"sunscreen|skin ?care|face ?wash|serum|moisturi[sz]er|make-?up|lipstick|kajal|mehndi|beauty|perfume|deodorant", {"beauty", "hair", "vlog", "fashion"}, False),
    (r"saree|kurta|sneaker|shoes?\b|t-?shirt|fashion|cloth(?:es|ing)|jewell?ery|handbag|\bbags?\b|watch(?:es)?\b|lingerie", {"fashion", "beauty", "vlog"}, False),
    (r"protein|gym|fitness|yoga|supplement", {"fitness", "food", "sports", "vlog"}, False),
    (r"insurance|mutual fund|bank|loan|credit card|invest", {"money", "home", "parenting", "tech"}, False),
    (r"\bbooks?\b|novel|course|coaching|exam|ed-?tech|learn|notebook|stationery|\bpens?\b", {"study", "books", "vlog"}, False),
    (r"baby|diaper|toys?\b", {"parenting", "home"}, False),
    (r"hotel|travel|flight|luggage|trip", {"travel", "vlog", "outdoors"}, False),
    (r"furniture|mattress|paint|kitchen|cookware|cleaner|detergent|home", {"home", "food", "diy", "parenting"}, True),
    (r"\btea\b|coffee|bakery|cake|bread|snack|chocolate|biscuit|noodle|juice|\bfood|masala|water|drink|lunch ?box|whisky|beer|wine", {"food", "home", "vlog", "travel", "fitness"}, True))
_SALES = re.compile(r"\bsales?\b|\borders?\b|\bsell\b|revenue|conversion|\broi\b|installs?|sign.?ups?", re.I)
_WHO = re.compile(r"\bC\d{3,4}\b", re.I)
AGES = {"students": "18 to 24", "adults": "25 and over", "teens": "teenagers"}
ANSWERS = (("everyone", r"every|\bany|\ball\b|both|no preference"), ("teens", r"teen|school|13|under 18"),
           ("students", r"stud|colleg|young|18|gen ?z"), ("adults", r"adult|parent|working|25|30|40|profession|older"))


def read_goal(text):
    product = next(((t, u) for r, t, u in PRODUCTS if re.search(r, text, re.I)), None)
    group, legal = product_audience(text)
    return {"goal": text, "budget": read_budget(text), "topics": product[0] if product else ALL, "known": bool(product), "universal": bool(product and product[1]),
            "group": group, "legal": legal, "sales": bool(_SALES.search(text)), "include": [], "exclude": [], "asked": None, "quotes": {}}


def money(s):
    """What may be spent, after anything the client keeps back."""
    return s["budget"]


def usable(s, cands):
    """Creators that may be paid for this product, then those left out with a reason."""
    keep, out = suit([c for c in cands if not c["flag"]], s["group"])
    out += [c | {"fit_why": "this is a company or newsroom channel" if c["flag"] == "org" else "their subject needs a person's decision first"} for c in cands if c["flag"]]
    if s["topics"]:
        out += [c | {"fit_why": f"their videos are mostly about {c['topic']}"} for c in keep if c["topic"] not in s["topics"]]
        keep = [c for c in keep if c["topic"] in s["topics"]]
    # a limit is a limit: nobody can ask for a creator past it, only raise the budget
    over = lambda c: s["budget"] and c["price"] > c.get("cap", 1) * money(s) and c.get("cap", 1) < 1
    out += [c | {"over": True, "fit_why": f"their viewers' age is unclear, so at most {rupees(c['cap'] * money(s))} of this budget may go to them, and they cost {rupees(c['price'])}"} for c in keep if over(c)]
    return [c for c in keep if not over(c)], out


def make(s, cands, noise):
    return plan(usable(s, cands)[0], money(s), noise, s["include"], s["exclude"])


def question(s, cands, noise):
    """The one thing worth asking now, or None."""
    if not s["budget"]:
        return "budget", "What is the total budget, in rupees?"
    if s["asked"] != "product" and not s["known"]:
        return "product", "What are you promoting?"
    if s["asked"] is None and s["group"] == "everyone" and not s["universal"]:
        if ask_needed([make(s | {"group": g}, cands, noise) for g in ("everyone", "students", "adults")]):
            return "group", "Who is it mainly for: students, working adults, or everyone?"
    return None


def answer(s, asked, text):
    s = s | {"asked": asked}
    if asked == "budget":
        n = read_budget(text) or read_budget("₹" + text.strip())
        return s | {"budget": n, "asked": None if n is None else s["asked"]}
    if asked == "product":
        new = read_goal(text)
        return s | {k: new[k] for k in ("topics", "known", "universal", "legal", "group")} if new["known"] else s
    return s | {"group": next((g for g, r in ANSWERS if re.search(r, text, re.I)), "everyone")}


NOT_IN = r"why (?:not|isn'?t|aren'?t|didn'?t|did you (?:not|leave|skip|ignore))|how come|what (?:if|about)|how about|left out|missing|not (?:in|on|here|there|included)\b|thought .*\bwould|where(?:'s| is)|n'?t (?:in|on|here|included)\b"
DROP = (r"\bdrop|remove|\bwithout|exclude|replace|\bswap|no more|get rid|take .*\bout\b|leave .*\bout\b|scrap|\bcut\b|kick|ditch|skip|\bavoid|\blose\b|not a fan|rather not|"
        r"(?:don'?t|do not|not|never) (?:\w+ )?(?:use|want|like|work|need|trust|pay)|\bhate|\bno to\b|anyone but|except")
KEEP = r"\badd\b|include|\bkeep|must have|has to be|have to have|needs? to be|\bwant|bring|\bput\b|\bget (?:me|us)|stick with|\bneed\b|love|insist|make sure|\buse\b|yes to|definitely"
ASKING = r"\?|\bwhat|\bwhy|tell me|explain|worth|expensive|pricey|cost|justify"
RISK = r"wrong|risk|\bfail|\bsure\b|trust|worst|guarantee|confiden|reliab|accura|flop|doesn'?t work|won'?t work|bad case|certain|\blose\b|downside|catch\b|believe|bet\b"
YES = r"approve|go ahead|looks? (?:good|great|fine)|confirm|lock it|let'?s (?:do|go)|\bdone\b|^(?:ok|okay|yes|yep|perfect|great|fine|sure)\b.*|\bproceed|book (?:it|them)|ship it|happy with|sounds good|i'?m in"
NO = r"\bnot\b|don'?t|\bbefore\b|n'?t\b|\bwait\b|hold on|\bno\b|\bbut\b|\?|unless|later"
WHY = r"\bwhy|how did|how do you|explain|reason|thinking|come from|give up|gave up|giving up|walk me|based on|what makes|logic|how.*(?:chose|choose|pick|decide)"


def intent(text):
    """What a follow-up asks for: why_not, why, risk, drop, keep, budget, approve or unknown. Unclear stays unknown: we ask again, never guess."""
    who, t = [x.upper() for x in _WHO.findall(text)], text.lower().replace("’", "'")
    if who:
        if len(set(who)) > 1 and re.search(r"instead|swap|replace|rather than|\bfor c\d", t):
            return "unknown", who          # two creators, opposite wishes: too easy to get backwards
        if re.search(NOT_IN, t):
            return "why_not", who
        if re.search(DROP, t):
            return "drop", who
        if re.search(ASKING, t):
            return "why", who
        return ("keep" if re.search(KEEP, t) else "unknown"), who
    if read_budget(text):
        return "budget", read_budget(text)
    if re.search(WHY, t):
        return "why", None
    if re.search(YES, t) and not re.search(NO, t):
        return "approve", None
    return ("risk" if re.search(RISK, t) else "unknown"), None


def views(x):
    """Indian style, rounded down so a promise is never rounded up."""
    for unit, name in ((1e7, "crore"), (1e5, "lakh")):
        if x >= unit:
            return f"{int(x / unit * 10) / 10:g} {name}"
    return f"{int(x // 1000 * 1000):,}" if x >= 1000 else f"{int(x)}"


def _figures(*texts):
    """Figures as written in facts we computed, for the checker."""
    from app.language import _NUM, _value
    return [_value(m) for t in texts for m in _NUM.finditer(t)]


def worded(plain, model_text=None):
    """The model's wording if it adds no figure of its own, else the plain sentence."""
    bare = lambda t: _WHO.sub("", t)
    named = set(x.upper() for x in _WHO.findall(model_text or "")) <= set(_WHO.findall(plain))
    return model_text if model_text and named and check_numbers(bare(model_text), _figures(bare(plain))) else plain


def tell(s, p, cands, before=None):
    """The answer the manager reads first."""
    if not p.lines:
        return {"must_haves_cost_more_than_budget": "The creators you asked for cost more than this budget.",
                "budget_too_small": "This budget does not cover any suitable creator."}.get(p.note, "No creator here suits this product, so I would not spend the money.")
    top = p.lines[0]["id"]
    t = [f"Spend {rupees(p.spent)} on {len(p.lines)} creator{'s' * (len(p.lines) > 1)}. Expect about {views(p.mid)} views, and plan on at least {views(p.floor)}."]
    if money(s) < s["budget"]:
        t.append(f"{rupees(s['budget'] - money(s))} is kept back, as you asked.")
    if money(s) - p.spent > .1 * s["budget"]:
        t.append(f"{rupees(money(s) - p.spent)} stays unspent: "
                 + ("I stop at ten creators so you can manage them." if len(p.lines) == MAX_CREATORS else "no other suitable creator is worth it."))
    if before and views(p.mid) == views(before.mid):
        t.append("The expected views stay the same as in the last plan.")
    elif before:
        t.append(f"Compared with the last plan, {'views fall' if p.mid < before.mid else 'views rise'} from about {views(before.mid)} to {views(p.mid)}.")
    lost = [c for c in usable(s, cands)[1] if c["id"] in s["include"]]
    t += [f"{c['id']}, who you asked for, had to come out because {c['fit_why']}." for c in lost]
    if s["sales"]:
        t.append("I can forecast views, not sales, so track orders with a code for each creator.")
    if s["legal"]:
        t.append("Advertising this product is restricted in India. Get a legal check before paying anyone.")
    if s["group"] == "adults_only":
        t.append("Creators whose videos point to young viewers are left out. Ask the rest for their audience age report before paying.")
    risk = max(p.lines, key=lambda x: x["share_of_risk"])
    t.append(f"The largest payment goes to {top}. If the plan falls short, {risk['id']} is the most likely reason.")
    return " ".join(t)


def tell_why_not(s, who, cands, current, noise):
    keep, out = usable(s, cands)
    left = next((c for c in out if c["id"] == who), None)
    if left:
        return f"{who} is left out because {left['fit_why']}.", None
    status, p = why_not(keep, money(s), noise, who, current)
    if status == "compared":
        likely, least = p.mid > current.mid, p.floor > current.floor
        score = lambda x: sum(expected(c) for c in keep if c["id"] in x.ids)
        missed = score(p) > score(current)        # the planner's search is fast, not exhaustive
        return (f"With {who}, expect about {views(p.mid)} views instead of {views(current.mid)}, and at least {views(p.floor)} instead of {views(current.floor)}. " +
                (f"You are right: my search missed this. Add {who}." if likely and least and missed else
                 f"Both numbers are better. I left {who} out because I also count rare big hits, and there they come out behind. If you want certainty, add them." if likely and least else
                 "More likely views, but a weaker promise. I would leave them out." if likely else
                 f"A stronger promise, but fewer likely views. Add {who} if certainty matters more to you." if least else
                 "The money works harder elsewhere.")), p
    return {"already_in": f"{who} is already in the plan.", "unknown": f"I have no forecast for {who} in this campaign period."}.get(status, f"{who} costs more than the whole budget."), None


def turn(s, text, cands, current, noise):
    """One follow-up. Returns (state, plan, reply)."""
    kind, x = intent(text)
    if kind == "why_not":
        return s, current, tell_why_not(s, x[0], cands, current, noise)[0]
    if kind in ("drop", "keep", "budget"):
        if kind == "budget":
            new = s | {"budget": x}
        else:
            ids = {c["id"] for c in usable(s, cands)[0]}
            if kind == "keep" and any(i not in ids for i in x):
                return s, current, tell_why_not(s, next(i for i in x if i not in ids), cands, current, noise)[0]
            a, b = ("include", "exclude") if kind == "keep" else ("exclude", "include")
            new = s | {a: sorted({*s[a], *x}), b: [i for i in s[b] if i not in x]}
        p = make(new, cands, noise)
        return (new, p, tell(new, p, cands, current)) if p.lines else (s, current, tell(new, p, cands) + " I kept the last plan.")
    if kind == "approve":
        return s | {"approved": True}, current, f"Approved: {rupees(current.spent)} across {len(current.lines)} creators. Nothing has been sent to anyone."
    if kind == "risk":
        r = max(current.lines, key=lambda q: q["share_of_risk"])
        return s, current, (f"It could fall short. {r['id']} is the most likely reason. Below {views(current.floor)} views in total, my forecast was wrong. "
                            "Prices here are simulated, so confirm them first.")
    if kind == "why":
        ids = {q["id"]: q for q in current.lines}
        who = x[0] if x else current.lines[0]["id"]
        if who not in ids:
            return s, current, tell_why_not(s, who, cands, current, noise)[0]
        q = ids[who]
        return s, current, f"{who} is expected to bring about {views(q['mid'])} views for {rupees(q['spend'])}, and suits the product: {next(c for c in cands if c['id'] == who).get('fit_why') or 'their videos match it'}."
    return s, current, "I am not sure what you want changed, so I changed nothing. You can change the budget, ask about a creator, or approve the plan."
