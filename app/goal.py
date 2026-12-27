"""Reads a change to the plan said in plain words.
shortcut: this keyword reader understood 39 of 80 phrasings it had not seen, so the language model reads whatever it cannot."""
import re

from .language import read_budget

_WHO = re.compile(r"\bC\d{3,4}\b", re.I)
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
