"""Reads the manager's money figures and stops any sentence that contains a figure we did not compute."""
import re

UNIT = {"k": 1e3, "thousand": 1e3, "l": 1e5, "lac": 1e5, "lacs": 1e5, "lakh": 1e5, "lakhs": 1e5, "m": 1e6, "mn": 1e6,
        "million": 1e6, "cr": 1e7, "crore": 1e7, "crores": 1e7, "billion": 1e9, "bn": 1e9}
_U = "|".join(sorted(UNIT, key=len, reverse=True))
_NUM = re.compile(rf"(?P<cur>₹|\brs\.?|\binr|[$€£])?\s*(?P<n>\d[\d,]*(?:\.\d+)?)\s*(?P<u>(?:{_U})\b)?", re.I)
_NOT_MONEY = re.compile(r"\s*\+?\s*(?:views?|followers?|subscribers?|people|users?|students?|customers?|impressions?|creators?)\b", re.I)
WORDS = {w: i for i, w in enumerate("two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                                    "sixteen seventeen eighteen nineteen twenty".split(), 2)}
WORDS |= {"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
          "thousand": 1e3, "lakh": 1e5, "lakhs": 1e5, "million": 1e6, "crore": 1e7, "crores": 1e7, "billion": 1e9,
          "dozen": 12, "double": 2, "twice": 2, "triple": 3, "half": .5, "third": 1 / 3, "quarter": .25}
_WORD = re.compile(r"\b(" + "|".join(WORDS) + r")\b", re.I)


def _value(m):
    return float(m["n"].replace(",", "")) * UNIT.get((m["u"] or "").lower(), 1)


_SPOKEN = re.compile(r"\b(" + "|".join(k for k, v in WORDS.items() if 2 <= v <= 90 and k not in ("double", "twice", "triple", "dozen")) + r"|one)\s+(?=lakhs?\b|crores?\b)", re.I)


def read_budget(text):
    """Rupees the manager named, or None when missing, foreign or unclear (then we ask, never guess)."""
    text = _SPOKEN.sub(lambda m: f"{(WORDS | {'one': 1})[m[1].lower()]} ", text)
    found = []
    for m in _NUM.finditer(text):
        cur = (m["cur"] or "").strip()
        if _NOT_MONEY.match(text, m.end()):
            continue
        if cur in ("$", "€", "£"):
            return None
        if cur or m["u"] or _value(m) >= 10_000:
            found.append((m.start(), _value(m)))
    if len({v for _, v in found}) > 1:       # "from 10 lakh to 6 lakh" means 6
        to = re.search(r"\bfrom\b.+\bto\b", text, re.I)
        return found[-1][1] if to and found[-1][0] >= to.end() - 1 else None
    return found[0][1] if found and found[0][1] > 0 else None


# rupees for one unit (rounded RBI/FBIL reference rates of 24 December 2026) and the step prices are rounded to
CURRENCY = {"₹": (1, 500), "$": (93, 5), "€": (99, 5), "£": (119, 5)}
_NAMES = {"$": r"us ?\$|usd|(?:us )?dollars?", "€": r"eur(?:os?)?", "£": r"gbp|pounds?(?: sterling)?|quid"}


def read_money(text):
    """(amount, currency) as the manager wrote it. The currency is None when no sign or name was given; the amount is None when unclear."""
    for sign, names in _NAMES.items():
        text = re.sub(rf"(?<![a-z])(?:{names})\s*(?=\d)", sign, text, flags=re.I)
        text = re.sub(rf"(\d[\d,.]*\s*(?:(?:{_U})\b)?)\s*(?:{names})\b", lambda m: sign + m[1], text, flags=re.I)
        text = re.sub(rf"(?<![\d{sign}])(\d[\d,.]*\s*(?:(?:{_U})\b)?)\s*{re.escape(sign)}(?!\s*\d)", lambda m: sign + m[1], text, flags=re.I)
    text = re.sub(r"€\s*\d{1,3}(?:\.\d{3})+(?!\d)", lambda m: m[0].replace(".", ""), text)          # 25.000 € is twenty-five thousand
    signs = {c for c in "$€£" if re.search(re.escape(c) + r"\s*\d", text)}
    local = bool(re.search(r"₹|\brs\.?\s*\d|\binr\b|\blakhs?\b|\blacs?\b|\bcrores?\b", text, re.I))
    if len(signs) + local > 1:
        return None, None
    cur = next(iter(signs), "₹" if local else None)
    return read_budget(re.sub(r"[$€£]\s*(?=\d)", "₹", text)), cur


def cash(x, cur="₹"):
    """An amount held in rupees, as the manager's own currency."""
    return rupees(x) if cur == "₹" else f"{cur}{round(x / CURRENCY[cur][0]):,}"


def rupees(x):
    """1000000 -> ₹10,00,000"""
    s = str(int(round(x)))
    head, tail = s[:-3], s[-3:]
    while head:
        tail, head = head[-2:] + "," + tail, head[:-2]
    return "₹" + tail


def check_numbers(text, allowed):
    """True only if every figure in the text, in digits or words, is one we supplied."""
    ok = lambda v: any(abs(v - a) <= 1e-6 * max(1, abs(a)) for a in allowed)
    if not all(ok(_value(m)) for m in _NUM.finditer(text)):
        return False
    rest = _NUM.sub(" ", text)               # "10 lakh" is one figure, already checked
    return all(ok(WORDS[m[1].lower()]) for m in _WORD.finditer(rest))


_PART = {"half": .5, "a third": 1 / 3, "a quarter": .25}


def new_budget(text, now, read=read_budget):
    """The budget a follow-up asks for, including "cut it by half", "20% less" and "add 2 lakh". None when no budget is named."""
    t = text.lower()
    down, up = re.search(r"\bcut|reduc|less|lower|trim|slash|decreas|\bdrop|halve|smaller", t), re.search(r"\badd|increas|more|raise|extra|\bup\b|double", t)
    share = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent)", t)
    part = float(share[1]) / 100 if share else .5 if "halve" in t else next((v for k, v in _PART.items() if re.search(rf"\b{k}\b", t)), None)
    if re.search(r"\bdouble (?:it|(?:the |my |our )?(?:budget|money|spend))\b", t):
        return now * 2
    if part is not None and re.search(r"budget|money|spend|it\b|less|more", t) and bool(down) != bool(up):
        return now * (1 - part if down else 1 + part) if part < 1 or up else None
    amount = read(text)
    if amount and re.search(r"\bby\b|\bless\b|\bextra\b|\bmore\b|\badd\b|\banother\b", t) and not re.search(r"\bto\b|more than|less than|\bonly\b", t) and bool(down) != bool(up):
        amount = now - amount if down else now + amount
    return amount if amount and amount > 0 else None
