"""The live site: one page and one address, POST /api. The browser holds the conversation; every plan is worked out again here, so a
changed browser can only ask for a different plan, never for a false figure. Run: python3 -m app.main"""
import hashlib
import json
import re
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

from . import brief, deck, desk, gates, market, pack as packs, roster, rules, voice
from .desk import tally
from .language import CURRENCY, cash
from .planner import lean

HERE = Path(__file__).resolve().parent
WEEKS, _, K = market.data()
LIMIT, FIRST_WEEK = 500, 17995
FILES = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"), "/app.js": ("app.js", "text/javascript"), "/silk.js": ("silk.js", "text/javascript"), "/deck.js": ("deck.js", "text/javascript"), "/icon.svg": ("icon.svg", "image/svg+xml"),
         "/site.webmanifest": ("site.webmanifest", "application/manifest+json"), "/share.jpg": ("share.jpg", "image/jpeg"), **{f"/{n}.png": (f"{n}.png", "image/png") for n in ("apple-touch-icon", "icon-192", "icon-512", "icon-mask")}}
SAFE = {"Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
                                   "img-src 'self' data: blob:; media-src blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-cache"}
AGE = {"good": "Fits", "unclear": "Unclear"}
AGES, JUMP = "Their YouTube Studio viewer-age report", "Their explanation for a sudden jump in followers"
coarse = lambda x, n=2: int(float(f"{x:.{n}g}"))          # figures leave here rounded, so nobody can look a creator up by them


class Bad(ValueError):
    pass


def week_name(day):
    d = date(1970, 1, 1) + timedelta(days=day)
    d -= timedelta(days=d.weekday())
    return f"{d.day} {d:%B %Y}"


def clean(raw, day):
    """Only the fields we know, with values we could have written ourselves."""
    if not isinstance(raw, dict):
        raise Bad("state")
    have, cur = set(WEEKS[day]["id"]), raw.get("cur") if raw.get("cur") in list(CURRENCY) else "₹"
    who = lambda k: sorted({i for i in (raw.get(k) if isinstance(raw.get(k), list) else []) if isinstance(i, str) and i in have})[:20]
    n = raw.get("budget")
    s = {"goal": str(raw.get("goal", ""))[:LIMIT], "budget": float(n) if type(n) in (int, float) and 0 < n <= desk.MOST_MONEY / CURRENCY[cur][0] else None, "cur": cur,
         "product": raw.get("product") if raw.get("product") in [p[0] for p in brief.PRODUCTS] else None, "include": who("include"), "exclude": who("exclude"), "rules": rules.clean(raw.get("rules")),
         "asked": raw.get("asked") if raw.get("asked") in ("budget", "product") else None, "approved": raw.get("approved") is True, "seen": raw.get("seen") is True}
    return s | {"quotes": desk.clean_quotes(raw.get("quotes"), s, day)}


def titled(s):
    """The goal as typed, with today's budget added if the words name another one or none."""
    named = desk.read_money(desk.VIEWS.sub("", s["goal"]))[0]
    return s["goal"] if named == s["budget"] else f"{s['goal'].rstrip('. ')}, {'now ' if named else ''}{cash(s['budget'] * desk.rate(s), s['cur'])}"


def seal(day, p):
    """A fingerprint of what was promised: week, payments and floor. Change any of them and it no longer matches."""
    return hashlib.sha256(json.dumps([day, sorted((x["id"], x["spend"]) for x in p["lines"]), round(p["floor"])]).encode()).hexdigest()[:12]


def words(p, cur):
    return {"mid": tally(p["mid"], cur), "floor": tally(p["floor"], cur), "high": tally(p["high"], cur), "spent": cash(p["spent"], cur)}


def holds(x):
    return (["Their audience age report, from YouTube Studio or Instagram Insights"] if x["proof"] == "own" else [AGES] if x["proof"] else []) + ([JUMP] if x["jump"] else [])


def lines_of(p, cur, product):
    out = []
    for x in p["lines"]:
        hold = holds(x)
        first = round(x["spend"] * gates.FIRST / desk.CURRENCY[cur][0]) * desk.CURRENCY[cur][0]
        out.append({"id": x["id"], "topic": desk.spoken(x["top"]), "main": x["top"][0][0] if x["top"] else "mixed", "posts": x["posts"], "spend": x["spend"], "pay": cash(x["spend"], cur), "one": cash(x["price"], cur), "share": round(x["spend"] / p["spent"], 4),
                    "first": cash(first, cur), "later": cash(x["spend"] - first, cur), "up": first, "each": cash(1000 * x["spend"] / max(x["views"], 1), cur), "views": coarse(x["views"]), "mid": tally(coarse(x["views"]), cur), "floor": tally(coarse(x["low"]), cur),
                    "risk": round(100 * x["risk"]), "fit": round(100 * x["fit"]), "age": AGE[x["age"]], "hold": hold, "quoted": bool(x.get("quoted")), "india": bool(x.get("india")), "gates": gates.gates(cur, product, hold)[1]})
    return out


def money_terms(s, p, topic, who):
    """How this plan's money moves, for the whole plan or one creator, with the same amounts the page shows."""
    cur, product = s["cur"], desk.about(s)["product"]
    L = [x for x in lines_of(p, cur, product) if who in (None, x["id"])]
    up, waits = sum(x["up"] for x in L), [x for x in L if x["hold"]]
    return gates.terms(topic, cur, product, cash(up, cur), cash(sum(x["spend"] for x in L) - up, cur), who, len(waits), sorted({h for x in waits for h in x["hold"]}))


def shown(s, p, day, full=True):
    """Everything the page draws for one plan. full=False leaves out the parts only the report needs."""
    cur, B = s["cur"], s["budget"] * desk.rate(s)
    keep, out = desk.people(s, day)
    b = desk.about(s)
    L = lines_of(p, cur, b["product"])
    up, waits = sum(x["up"] for x in L), [x for x in L if x["hold"]]
    stopped = [{"id": x["id"], "spend": cash(x["price"] * x["posts"], cur), "money": x["price"] * x["posts"], "why": x["why"]} for x in desk.stopped(s, keep, out)]
    unclear = [x for x in L if x["age"] == "Unclear"]
    limit = roster.UNCLEAR_CAP * desk.held_back(s)
    chosen = desk.ids(p)
    top = lambda cs: sorted(cs, key=lambda c: -roster.worth(c))
    share = min(roster.share_cap(desk.held_back(s)), s["rules"]["share"] or 1) * desk.held_back(s)
    near = [c for c in top(keep) if c["id"] not in chosen and c["price"] <= min(share, desk.held_back(s)) and c["age"] == "good"][:3]
    cut = float(f"{s['budget'] * .6:.1g}")
    locals_ = sum(x["india"] for x in L)
    d = {"cur": cur, "rate": desk.rate(s), "goal": titled(s), "product": b["product"], "week": week_name(day), "words": words(p, cur), "floor": coarse(p["floor"], 3), "mid": coarse(p["mid"], 3), "high": coarse(p["high"], 3), "spent": p["spent"], "budget": B, "budget_words": cash(B, cur),
         "left": B - p["spent"], "left_words": cash(B - p["spent"], cur), "kept": desk.kept(s, p), "small": len(L) < roster.SMALL + 1, "creators": len(L), "videos": sum(x["posts"] for x in L), "lines": L, "quoted": sum(x["quoted"] for x in L), "rules": rules.said(s["rules"]),
         "futures": [coarse(v, 3) for v in np.sort(p["totals"])], "split": {"up": cash(up, cur), "later": cash(p["spent"] - up, cur), "share": round(up / p["spent"], 3)},
         "scout": desk.scouted(b, day), "law": gates.RULES[cur][0], "note": gates.note(cur, b["product"]), "legal": b["legal"],
         "audit": {"waits": cash(sum(x["spend"] for x in waits), cur) if waits else "", "waiting": len(waits), "stopped": stopped, "stopped_words": cash(sum(x["money"] for x in stopped), cur), "cap": cash(limit, cur), "capped": len(unclear), "capped_words": cash(sum(x["spend"] for x in unclear), cur)},
         "others": [{"id": c["id"], "topic": desk.spoken(c["top"]), "pay": cash(c["price"], cur)} for c in near], "cut": cash(cut * desk.rate(s), cur),
         "where": f"{locals_} of these {len(L)} creators often talk{'s' * (locals_ == 1)} about India. The rest are English-speaking creators from anywhere: the public test data names no country." if cur == "₹" and locals_ else
                  "These are English-speaking creators from anywhere: the public test data names no country."}
    if not full:
        return d
    who = max(p["lines"], key=lambda x: x["risk"])["id"]
    calm = desk.make(s | {"exclude": [*s["exclude"], who], "include": [i for i in s["include"] if i != who]}, day)
    d |= {"curve": curve(s, p, day), "safer": {"id": who} | words(calm, cur) if calm["lines"] and calm["floor"] > p["floor"] * 1.05 else None}
    return d | {"problems": problems(s, p, d, calm, day)}


def curve(s, p, day):
    """What other budgets would promise, from the same planner."""
    out = []
    for k in (.4, .7, 1, 1.5, 2.5):
        b = s["budget"] if k == 1 else float(f"{s['budget'] * k:.2g}")
        q = p if k == 1 else desk.make(s | {"budget": b, "include": s["include"] if k > 1 else []}, day, 1000)
        if q["lines"] and b * desk.rate(s) <= desk.MOST_MONEY:
            out.append({"budget": b * desk.rate(s), "words": cash(b * desk.rate(s), s["cur"]), "floor": coarse(q["floor"], 3), "mid": coarse(q["mid"], 3), "spent": q["spent"], "now": k == 1, "creators": len(q["lines"])})
    return out


def problems(s, p, d, without, day):
    """What could go wrong with this plan, how big it is, and what we do about it. Every figure is worked out from this plan."""
    out, cur, a = [], s["cur"], d["audit"]
    add = lambda what, size, answer: out.append({"what": what, "size": size, "answer": answer})
    if a["stopped"]:
        x = a["stopped"][0]
        add("Wrong audience", f"{a['stopped_words']} stopped", f"The forecast wanted {', '.join(y['id'] for y in a['stopped'][:4])}{' and others' if len(a['stopped']) > 4 else ''}. The Auditor said no: {x['why']}.")
    if a["waiting"]:
        add("Viewer ages are not public", f"{a['waits']} waits", f"{a['waiting']} of {d['creators']} creators must send proof before any payment, such as their own YouTube Studio age report.")
    risk = max(p["lines"], key=lambda x: x["risk"])
    f = lambda q: tally(q["floor"], cur)
    add("Too much rides on one creator", f"{risk['id']} carries {risk['risk']:.0%} of the risk", (f"Without {risk['id']} the plan still promises at least {f(without)} views, for {cash(without['spent'], cur)}." if without["floor"] <= p["floor"] * 1.005 else
        f"A plan without {risk['id']} promises more: at least {f(without)} views, most likely {tally(without['mid'], cur)}. If certainty matters more than reach, say “drop {risk['id']}”.") if without["lines"] else "There is no backup at this budget, so confirm this creator first.")
    up = desk.make(s | {"include": []}, day, 1000, cands=[c | {"price": c["price"] * 1.2} for c in desk.people(s, day)[0]])
    if up["lines"]:
        add("Creators may ask for more", f"{d['quoted']} of {d['creators']} prices are quotes" if d["quoted"] else "Prices here are simulated", f"If every price were 20% higher, the plan would promise at least {f(up)} views. Get quotes before you commit.")
    add("The forecast may miss", f"{f(p)} to {tally(p['high'], cur)} views", "Promise your boss the lower number. Pay the first quarter, then lean the rest towards whoever does best: that brought 5% more later views in our sealed test.")
    if a["capped"]:
        add("Unclear viewer age", f"At most {a['cap']} each", f"{a['capped']} creator{'s' * (a['capped'] > 1)} in this plan could not be placed by age, so nobody like that may take more than 15% of the budget.")
    if d["legal"]:
        add("Restricted product", "Advertising law", "Advertising this product is restricted. Get a legal check before paying anyone.")
    return out


def got(p, day):
    """What each planned post really got. A repeat we cannot see counts as that creator's average."""
    real, out = WEEKS[day]["real"], {}
    for x in p["lines"]:
        r = real[x["row"]]
        out[x["id"]] = sum(r[:x["posts"]]) + max(x["posts"] - len(r), 0) * float(np.mean(r))
    return out


RIVALS = {"Most-followed creators": lambda w: lambda c: -w["subs"][c["row"]], "Highest usual views": lambda w: lambda c: -c["usual"]}


def rival(keep, w, key, money):
    """What the same money, on creators who suit the product just as well, really got when they are picked by one simple number."""
    left, total = money, 0
    for c in sorted(keep, key=key(w)):
        if c["price"] <= left:
            left -= c["price"]
            total += w["real"][c["row"]][0]
    return total


def reveal(s, p, day):
    """What the creators' next posts really got, and the same brief in every other week, next to two simpler ways of spending the same money."""
    cur, real, w = s["cur"], got(p, day), WEEKS[day]
    total = sum(real.values())
    first = {x["id"]: w["real"][x["row"]][0] / x["usual"] for x in p["lines"]}
    after = lean(np.array([first[x["id"]] for x in p["lines"]]))
    fresh, weeks, sums = s | {"include": [], "exclude": [], "quotes": {}}, [], []
    for t in WEEKS:
        now = s if t == day else fresh
        q = p if t == day else desk.make(now, t)
        if q["lines"]:
            n, keep = total if t == day else sum(got(q, t).values()), desk.people(now, t)[0]
            sums.append([n, *(rival(keep, WEEKS[t], key, q["spent"]) for key in RIVALS.values())])
            weeks.append({"day": t, "name": week_name(t), "now": t == day, "held": bool(n >= q["floor"]), "got": tally(coarse(n, 3), cur), "floor": tally(q["floor"], cur), "beat": [bool(n > x) for x in sums[-1][1:]]})
    said = lambda n: {"views": coarse(n, 3), "words": tally(coarse(n, 3), cur)}
    here = next(x for x, k in zip(sums, weeks) if k["now"])
    return {"total": coarse(total, 3), "total_words": tally(coarse(total, 3), cur), "floor_held": bool(total >= p["floor"]), "weeks": weeks, "all": [{"name": n} | said(sum(x[i] for x in sums)) for i, n in enumerate(["This way of planning", *RIVALS])],
            "lines": [{"id": x["id"], "views": coarse(real[x["id"]]), "real": tally(coarse(real[x["id"]]), cur), "next": round(100 * float(v)), "times": round(first[x["id"]], 1)} for x, v in zip(p["lines"], after)],
            "rivals": [{"name": n} | said(here[i + 1]) for i, n in enumerate(RIVALS)]}


def moved(s, a, b):
    """What changed between two plans, in words."""
    cur = s["cur"]
    def row(name, x, y, f):
        return {"name": name, "was": f(x), "now": f(y), "by": ("" if f(x) == f(y) else ("+" if y > x else "−") + f(abs(y - x))), "up": bool(y > x)}
    return {"rows": [row("At least", a["floor"], b["floor"], lambda v: tally(v, cur)), row("Most likely", a["mid"], b["mid"], lambda v: tally(v, cur)), row("Spent", a["spent"], b["spent"], lambda v: cash(v, cur)), row("Creators", len(a["lines"]), len(b["lines"]), str)],
            "out": [x["id"] for x in a["lines"] if x["id"] not in desk.ids(b)][:60], "in": [x["id"] for x in b["lines"] if x["id"] not in desk.ids(a)][:60]}


def own_list(q):
    """The manager's own shortlist, priced and tested from the figures they typed."""
    cur = q.get("cur") if q.get("cur") in list(CURRENCY) else "₹"
    n = q.get("budget")
    p = desk.shortlist(q.get("rows"), cur, n if type(n) in (int, float) and 0 < n <= desk.MOST_MONEY / CURRENCY[cur][0] else None)
    if not p:
        raise Bad("Add at least one creator with a price and their recent views.")
    if not p["lines"]:
        raise Bad("This budget does not cover anyone on the list.")
    L = lines_of(p, cur, None)
    times = {c["id"]: c["times"] for c in p["all"]}
    up = sum(x["up"] for x in L)
    dear = [c["id"] for c in p["all"] if c["times"] >= roster.DEAR]
    risk = max(L, key=lambda x: x["risk"])
    return {"own": True, "cur": cur, "rate": CURRENCY[cur][0], "goal": "Your shortlist", "words": words(p, cur), "floor": coarse(p["floor"], 3), "mid": coarse(p["mid"], 3), "high": coarse(p["high"], 3), "spent": p["spent"], "budget": p["budget"], "left": p["budget"] - p["spent"], "left_words": cash(p["budget"] - p["spent"], cur),
            "kept": f"{cash(p['budget'] - p['spent'], cur)} stays with you." if p["budget"] - p["spent"] > .05 * p["budget"] else "", "creators": len(L), "videos": len(L), "lines": [x | {"times": times[x["id"]]} for x in L], "skipped": [c["id"] for c in p["all"] if c["id"] not in desk.ids(p)], "dear": dear, "risky": risk["id"], "risk": risk["risk"],
            "futures": [coarse(v, 3) for v in np.sort(p["totals"])], "split": {"up": cash(up, cur), "later": cash(p["spent"] - up, cur), "share": round(up / p["spent"], 3)}, "law": gates.RULES[cur][0], "quoted": len(L), "small": len(L) < 5}


def reply(q):
    """One message in, one answer out."""
    if not isinstance(q, dict):
        raise Bad("request")
    do, day = q.get("do"), q.get("week")
    if do == "weeks":
        return {"weeks": [{"day": t, "name": week_name(t)} for t in WEEKS], "first": FIRST_WEEK, "subjects": brief.NAMES}
    if do == "list":
        return {"plan": own_list(q)}
    if type(day) is not int or day not in WEEKS:
        raise Bad("week")
    text, before, trial = str(q.get("text", "")).strip()[:LIMIT], None, None
    if do == "start":
        if not text:
            raise Bad("Write what you are promoting and your budget.")
        s = desk.start(text)
    else:
        s = clean(q.get("state"), day)
    if do == "answer":
        if not s["asked"] or not text:
            raise Bad("request")
        s = desk.answered(s, text)
    if do in ("start", "answer"):
        ask = desk.question(s)
        if ask:
            return {"state": s | {"asked": ask[0]}, "question": ask[1], "chips": ask[2]}
        s |= {"asked": None}
        no, money = desk.refused(s), s["budget"] and s["budget"] * desk.rate(s)
        if no:
            return {"state": s, "refused": {"goal": s["goal"], "left": cash(money, s["cur"]) if money else "", "kind": no[0], "why": {"local": "A creator’s viewers live everywhere, and only people near you can visit.", "trade": "A handful of business buyers decide this, and creators charge you for a crowd.", "banned": no[1]}[no[0]],
                                            "instead": {"local": "Local search listings and area-targeted ads fit this better. If you deliver nationally, tell me and I’ll plan it.", "trade": "Trade shows and direct outreach fit this better.", "banned": "The brand and the creator could both be prosecuted, so I won’t plan it."}[no[0]]}}
        if money > desk.MOST_MONEY:
            raise Bad("That budget is larger than I can plan for.")
        p = desk.make(s, day)
        if not p["lines"]:
            return {"state": s, "refused": {"goal": titled(s), "left": cash(money, s["cur"]), "kind": "nobody", "why": "No creator here suits this product at this budget.", "instead": "Try a larger budget, or describe the product another way."}}
        said = desk.tell(s, p)
    else:
        if not s["budget"] or desk.refused(s) or not desk.known(s):
            raise Bad("budget")
        p = desk.make(s, day)
        if not p["lines"]:
            raise Bad("There is no plan yet.")
        if do == "reveal":
            if not s["approved"]:
                raise Bad("Approve the plan first. That way nobody can peek.")
            return {"state": s | {"seen": True}, "reveal": reveal(s, p, day), "seal": seal(day, p)}
        if do == "approve":
            s |= {"approved": True}
            return {"state": s, "reply": f"Approved: {cash(p['spent'], s['cur'])} across {len(p['lines'])} creator{'s' * (len(p['lines']) > 1)}. Nothing has been paid or sent.", "seal": seal(day, p)}
        if do == "creator":
            if q.get("id") not in desk.ids(p):
                raise Bad("creator")
            fair, most = desk.fair_and_most(s, day, q["id"], p)
            return {"fair": cash(fair, s["cur"]), "most": cash(most, s["cur"]) if most else None}
        if do == "pack":
            return packs.build(s, shown(s, p, day), p, day)
        if do == "voice":          # one question or answer, by its number, so nobody can make us speak other words
            lines, i, part = packs.questions(s, shown(s, p, day)), q.get("n"), q.get("part")
            if type(i) is not int or not 0 <= i < len(lines) or part not in (0, 1) or type(part) is not int:
                raise Bad("question")
            return {"text": lines[i][part]}
        if do == "deck":
            return deck.slides(s, shown(s, p, day), reveal(s, p, day) if s["approved"] and s["seen"] else None)
        if do == "rules":
            new = s | {"rules": rules.clean(q.get("rules"))}
            before, p = p, desk.make(new, day)
            if not p["lines"]:
                raise Bad("No creator fits all of those rules, so I kept the last plan. Loosen one of them.")
            s, said = new, desk.tell(new, p)
        elif do == "quote":
            who, n = q.get("id"), q.get("amount")
            one = desk.clean_quotes({who: n}, s, day) if isinstance(who, str) else {}
            if n is None and who in s["quotes"]:
                s, before, said = s | {"quotes": {k: v for k, v in s["quotes"].items() if k != who}}, p, f"{who} is back to the simulated price."
                p = desk.make(s, day)
            elif one:
                before = p
                new, p, said = desk.quoted(s, day, one, p)
                if not p["lines"]:
                    raise Bad("At that price no plan is left, so I kept the last one.")
                s = new
            else:
                raise Bad("That price does not look right. Type a plain amount.")
        elif do == "say" and text:
            s, p, said, before, trial = desk.follow_up(s, day, text, p, lambda topic, who: money_terms(s, p, topic, who))
        else:
            raise Bad("request")
        if before:
            s = s | {"approved": False, "seen": False}
    out = {"state": s, "reply": said, "plan": shown(s, p, day)}
    if before:
        out["moved"] = moved(s, before, p)
    if trial:
        out |= {"trial": shown(s, trial, day, full=False), "moved": moved(s, p, trial), "with": next(iter(desk.ids(trial) - desk.ids(p)), None) if len(desk.ids(trial) - desk.ids(p)) == 1 else re.search(r"C\d{4}", text, re.I)[0].upper()}
    return out


class handler(BaseHTTPRequestHandler):
    def _send(self, code, body, kind):
        self.send_response(code)
        for k, v in {**SAFE, "Content-Type": kind + "; charset=utf-8" * (kind[:4] in ("text", "appl") and "openxml" not in kind), "Content-Length": str(len(body))}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        name, kind = FILES.get(self.path.split("?")[0], (None, None))
        if not name:
            return self._send(404, b"Not found", "text/plain")
        self._send(200, (HERE / "static" / name).read_bytes(), kind)

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if self.path != "/api" or not 0 < size <= 20_000:
                raise Bad("request")
            q = json.loads(self.rfile.read(size))
            if isinstance(q, dict) and q.get("do") == "pptx":
                return self._send(200, deck.pptx(reply(q | {"do": "deck"})), "application/vnd.openxmlformats-officedocument.presentationml.presentation")
            if isinstance(q, dict) and q.get("do") == "zip":
                return self._send(200, packs.zipped(reply(q | {"do": "pack"}), reply(q | {"do": "deck"})), "application/zip")
            if isinstance(q, dict) and q.get("do") == "voice":
                return self._send(200, voice.mp3(reply(q)["text"]), "audio/mpeg")
            code, out = 200, reply(q)
        except OSError:
            code, out = 503, {"error": "The voice is not available right now."}
        except (ValueError, RecursionError) as e:      # Bad, wrong length, wrong encoding and broken JSON are all kinds of ValueError
            code, out = 400, {"error": str(e) if type(e) is Bad and re.search(r"\s", str(e)) else "I could not read that request. Please start again."}
        self._send(code, json.dumps(out, ensure_ascii=False).encode(), "application/json")

    def log_message(self, *a):       # the goal may be confidential, so nothing is logged
        pass


if __name__ == "__main__":
    print("Open http://localhost:8027")
    ThreadingHTTPServer(("127.0.0.1", 8027), handler).serve_forever()
