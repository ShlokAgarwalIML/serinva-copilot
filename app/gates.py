"""What the Campaign Auditor must see before the second payment is released. Which rules apply follows the currency of the brief.
Read on 27 December 2026: ASCI influencer guidelines with Addendum 2 (2025) and the CCPA's endorsement rules; FTC 16 CFR 255; ASA and CMA
guidance in the UK; the EU's Unfair Commercial Practices Directive. A checklist, not legal advice."""
import re

FIRST = .25          # paid up front; the rest is staged. The same split as in our staged-payment test
RULES = {"₹": ("ASCI and CCPA", "The post says “Ad” or “Sponsored” at the start, where nobody can miss it. Not only in the description or among hashtags."),
         "$": ("FTC", "The video itself says “Ad” or “Paid partnership” near the start, in clear words. The platform’s own tag is not enough alone."),
         "£": ("ASA and CMA", "The post is labelled “Ad” at the start, before anyone has to click or scroll."),
         "€": ("EU consumer law", "The post makes clear at the start that it is paid, in the viewer’s language. Check the wording each country asks for.")}
LONG = {"₹": "In a video of two minutes or more, the label stays on screen for the whole part about the product."}
FINANCE = {"₹": "If the post gives advice on shares or investments, the creator shows their SEBI registration number. For other money advice they show an IRDAI licence, or are a CA or CS. A general mention needs neither.",
           "$": "Your compliance team approves the script before filming. Paid investment tips must say who paid.",
           "£": "An FCA-authorised firm approves the script before filming.", "€": "Your national financial regulator’s advertising rules are checked before filming."}
HEALTH = {"₹": "Any technical health or nutrition claim comes from someone qualified, such as a doctor, nurse, dietitian or physiotherapist, who says so on screen.",
          "$": "Any health claim has evidence behind it, ready to show.", "£": "Any health claim has evidence behind it and is on the approved list.", "€": "Any health or nutrition claim is on the EU’s approved list."}
MONEY, CLAIMS = {"personal finance"}, {"health", "fitness", "food or drink", "sun and skin care", "hair care", "baby care"}


def gates(cur, product, hold=()):
    """(whose rules, what must be true before the second payment)."""
    law, label = RULES[cur]
    return law, [*(f"{x} has arrived." for x in hold), label, *([LONG[cur]] if cur in LONG else []), *([FINANCE[cur]] if product in MONEY else []), *([HEALTH[cur]] if product in CLAIMS else []),
                 "The post has been live for seven days and its views are confirmed from the creator’s own account."]


def note(cur, product):
    """The one rule for this product a manager must not miss."""
    if product in MONEY:
        return {"₹": "If giving technical or investment advice, creators must show SEBI registration (or CA/CS/IRDAI for non-investment advice) before the second payment."}.get(cur, FINANCE[cur])
    return ""


# questions about payment, a miss or the label. They are answered from the plan and never change it
_ASKING = re.compile(r"\?|^\W*(?:(?:so|and|but|ok|okay|wait)\W+)*(?:what|how|when|who|why|do|does|did|is|are|will|would|can|could|should|explain|tell me)\b", re.I)
_TOPICS = (("miss", r"\b(?:if|when)\b.*\b(?:miss(?:es|ed)?|under.?perform\w*|falls? short|flops?|fewer views|never (?:posts?|goes? live|uploads?)|(?:don'?t|doesn'?t|won'?t|fails? to) (?:deliver|post|upload|go live))\b"),
           ("label", r"disclos|\blabels?\b|#ad\b|\basci\b|\bccpa\b|\bftc\b|\basa\b|\bsebi\b|paid partnership|\bage (?:proof|report|check|gate)|(?:prove|proof|verify|check).*\bages?\b"),
           ("pay", r"up.?front|day (?:one|1)\b|first day|in advance|\badvance\b|\bstag(?:ed?|ing)\b|escrow|instal?lments?|milestone|second payment|\b(?:whole|full|entire) (?:fee|amount|payment|money|sum)|all (?:of )?(?:their|the) (?:fee|money)|held back|hold back|on hold|"
                   r"\b(?:when|how) (?:do|does|are|is|will|would|should)\b.*\b(?:paid|pay(?! off| for)|payments?|released?|get (?:their|the) money)\b|payment (?:terms|schedule|plan)|(?:money|payment|fee|rest)\b.*\breleased?\b"))


def asked(text):
    """'pay', 'miss' or 'label' for a question about how the money moves; otherwise nothing."""
    t = text.replace("’", "'")
    return next((k for k, r in _TOPICS if re.search(r, t, re.I)), None) if _ASKING.search(t) else None


def terms(topic, cur, product, up, later, who, waits, needs):
    """The answer, using only the plan's own amounts. who: one creator, or None for the whole plan. waits: how many must send the proof in needs."""
    law, label = RULES[cur]
    proof = f" Before that, {who or f'{waits} creator' + 's' * (waits > 1)} must also send: {'; '.join(x[0].lower() + x[1:] for x in needs)}." if waits else ""
    extra = f" {note(cur, product)}" if note(cur, product) else ""
    if topic == "miss":
        return f"The staged {later} is there for that. If a post never goes live or has no clear ad label, its second payment is not released. If views are low, you see it before that payment and can lean the money towards whoever did best. The {up} paid up front is not protected."
    if topic == "label":
        return f"{law} rules apply. {label} Until that is checked, the staged {later} waits.{proof}{extra}"
    return f"{who + ' does not get' if who else 'Nobody gets'} the whole fee on day one. {up} is paid up front and {later} is staged. The second payment waits for a clear ad label ({law}) and for the post to be live for seven days with its views confirmed.{proof}{extra}"
