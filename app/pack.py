"""What a team needs once a plan is approved: a message for each creator, a private negotiation sheet, a note to the boss, a checklist,
and the questions the boss will ask. Drafts only: nothing here sends anything. No message to a creator shows the budget, the plan or
what we would pay at most."""
import csv
import io
import re
import zipfile

from . import deck, desk, gates
from .desk import tally
from .language import cash

SHOWN = 12          # walk-away prices are worked out for this many of the largest payments


def code(who):
    return "SRV" + who[1:]


def message(s, p, q):
    brand, n = s["rules"]["client"] or "[brand]", q["posts"]
    need = "".join("\n- " + x.replace("Their ", "Your ") for x in q["hold"])
    first = round(q["offer"] * n * gates.FIRST / desk.rate(s)) * desk.rate(s)
    return (f"Subject: Paid video{'s' * (n > 1)} with {brand}\n\nHello [creator's name],\n\nWe would like to pay you to feature [product] in {'one video' if n == 1 else f'{n} videos'}.\n\nOur offer: {cash(q['offer'], s['cur'])} for {'one video' if n == 1 else 'each video, spread over several weeks'}, "
            f"the first live in the week of [date]. We pay {cash(first, s['cur'])} when you agree, and the rest once the checks below are done.\n\n"
            + (f"Before we can pay, please send:{need}\n\n" if need else "")
            + "The rest is released when:" + "".join("\n- " + x for x in q["gates"][len(q["hold"]):]) + f"\n\nPlease give your viewers the code {code(q['id'])}, so we can count orders from your video, and say only what you have tried and believe. It is a paid promotion, so the label matters to both of us.\n\n"
            "Does this work for you? If your price is different, tell us and we will reply by [date].\n\nThank you,\n[your name]")


def find(p, what):
    return next((x for x in p["problems"] if x["what"] == what), {"size": "", "answer": ""})


def boss(s, p):
    n, w, r = p["creators"], p["words"], find(p, "Too much rides on one creator")
    return (f"Subject: Approval needed: {w['spent']} for creators\n\nHello,\n\nI recommend spending {w['spent']} of our {p['budget_words']} on {n} creator{'s' * (n > 1)}.\n\n"
            f"What we get: at least {w['floor']} views. The most likely result is {w['mid']}.\n{p['kept'] + chr(10) if p['kept'] else ''}How it is paid: {p['split']['up']} up front, and {p['split']['later']} only after the ad label and the views are checked ({p['law']} rules).\n"
            f"The main risk: {r['size']}. {r['answer']}\n" + (f"Safeguard: {p['audit']['waits']} waits until creators send proof of their audience.\n" if p["audit"]["waits"] else "")
            + f"What I cannot promise: sales. We will count orders with a code for each creator.\nPrices: {prices(p)}\n\nThe presentation is attached. May I go ahead?\n\n[your name]")


def prices(p):
    n, k = p["creators"], p["quoted"]
    return ("all are simulated until creators send quotes." if not k else "all are quotes you entered." if k == n else f"{k} of {n} {'is a quote' if k == 1 else 'are quotes'} you entered; the rest are simulated.")


def steps(p):
    held = [q["id"] for q in p["lines"] if q["hold"]]
    some = ", ".join(held[:12]) + (f" and {len(held) - 12} more" if len(held) > 12 else "")
    return ["Send each creator their message. Use the opening offer, and keep the private sheet to yourself.", f"Type each reply into Serinva, such as \"{p['lines'][0]['id']} wants {cash(p['lines'][0]['spend'], p['cur'])}\". The plan reworks itself.",
            *([f"Collect proof from {some}. Pay nobody on this list before it arrives."] if held else []), "Agree the date, the paid-promotion label and the order code in writing.", "Approve the final plan again if any price changed.", f"Pay the first {p['split']['up']}.",
            *([p["note"]] if p["note"] else []), f"On the day each video goes live, check the label against {p['law']} rules.", f"After seven days, confirm the views and release the staged {p['split']['later']}. Lean it towards whoever did best.", f"Compare the real views with the promise of {p['words']['floor']}."]


def questions(s, p):
    """What a boss asks, with this plan's own answers. Short enough to say out loud."""
    w, get = p["words"], lambda what: find(p, what)["answer"]
    less = [q for q in p["curve"] if q["budget"] < p["budget"]]
    risk = max(p["lines"], key=lambda q: q["risk"])
    out = [("Why should I believe this number?", f"Because it is the low one. On 560 test campaigns with creators the model had never seen, plans reached their promise 92% of the time. The likely result is {w['mid']}, but hold me to {w['floor']}."),
           ("Why not just pay famous creators?", "In our tests, picking by followers brought fewer views for the same money. Choosing this way brought 1.3 to 2.5 times as many, depending on how creators set prices."),
           (f"What if {risk['id']} lets us down?", f"They carry {risk['risk']}% of the risk. " + get("Too much rides on one creator")),
           ("What if they ask for more money?", get("Creators may ask for more") or "Type the new price in and the plan reworks itself.")]
    if less:
        out.append(("Can we do it for less?", f"With {less[-1]['words']}, the plan promises at least {tally(less[-1]['floor'], p['cur'])} views instead of {w['floor']}."))
    return out + [("How many sales will this bring?", "I can't promise that, and I would not trust anyone who does. We forecast views. Each creator gets their own order code, so we can count sales as they come."),
                  ("Are these real prices?", prices(p)[0].upper() + prices(p)[1:]), ("What if a creator takes the money and hides the ad label?", f"They only get a quarter up front. {p['split']['later']} waits until the label is checked against {p['law']} rules."),
                  ("What if you are wrong?", f"Then we will know, because the promise is written down: {w['floor']} views. We pay a quarter first, and give more to whoever does best.")]


def build(s, p, plain, day):
    """The pack as the page shows it. p is the plan as shown, plain is the planner's own."""
    rows = []
    for i, q in enumerate(p["lines"]):
        one = q["spend"] / q["posts"]
        fair, most = desk.fair_and_most(s, day, q["id"], plain) if i < SHOWN else (one, one)
        rows.append(q | {"offer": min(fair, one), "most": max(most or one, one), "price": one})
    c = lambda x: cash(x, s["cur"])
    unit = lambda x: round(x / desk.rate(s))
    return {"creators": [{"id": q["id"], "text": message(s, p, q), "offer": c(q["offer"]), "price": c(q["price"]), "most": c(q["most"])} for q in rows],
            "boss": boss(s, p), "steps": steps(p), "questions": [list(x) for x in questions(s, p)],
            "sheet": [["Creator", "Videos about", f"Their price for one video ({s['cur']})", "Price is", "Open with", "Plan drops them above", "Videos", "Paid up front", "Staged", "Likely views", "At least", "Order code", "Needed before paying"]]
                     + [[q["id"], q["topic"], unit(q["price"]), "a quote" if q["quoted"] else "simulated", unit(q["offer"]), unit(q["most"]), q["posts"], q["first"], q["later"], q["mid"], q["floor"], code(q["id"]), "; ".join(q["hold"])] for q in rows]}


def zipped(d, slides):
    out, sheet = io.BytesIO(), io.StringIO()
    csv.writer(sheet).writerows(d["sheet"])
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("1 Checklist.txt", "\n\n".join(f"{i}. {x}" for i, x in enumerate(d["steps"], 1)))
        z.writestr("2 Email to your boss.txt", d["boss"])
        z.writestr("3 Presentation.pptx", deck.pptx(slides))
        z.writestr("4 Questions your boss may ask.txt", "\n\n".join(f"{q}\n{a}" for q, a in d["questions"]))
        z.writestr("5 PRIVATE negotiation sheet.csv", "\ufeff" + sheet.getvalue())
        for c in d["creators"]:
            z.writestr(f"6 Messages to creators/{re.sub(r'[^C0-9]', '', c['id'])}.txt", c["text"])
    return out.getvalue()
