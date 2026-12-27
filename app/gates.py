"""What the Campaign Auditor must see before the second payment is released. Which rules apply follows the currency of the brief.
Read on 27 December 2026: ASCI influencer guidelines with Addendum 2 (2025) and the CCPA's endorsement rules; FTC 16 CFR 255; ASA and CMA
guidance in the UK; the EU's Unfair Commercial Practices Directive. A checklist, not legal advice."""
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
