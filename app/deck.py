"""The presentation. One list of slides feeds both the full-screen show and the PowerPoint file, so they can never disagree.
A slide is {bg, title, notes, items}; items sit on a 1280 x 720 page. PowerPoint files are zipped XML, so no library is needed."""
import io
import zipfile
from math import log
from xml.sax.saxutils import escape

INK, PAPER, SOFT, LINE, BLUE, COPPER = "0B0D12", "FBFAF7", "6B6A6F", "DAD7D0", "27468F", "B9622F"
PALE, DIM = "F4F0E8", "A7A6AC"

# Lean v2's one run on creators it had never seen, from results/v2_locked.json, v2_agents_locked.json and v2_staged_locked.json.
EVIDENCE = [["What we tested", "Result", "What it means"],
            ["Forecast error, against simply using a creator's usual views", "7.3% lower", "7,967 paid posts by 1,754 creators the model had never seen"],
            ["The \"at least\" number", "Held 92% of the time", "560 test campaigns. We aim for 90%"],
            ["The \"most likely\" number", "1.5% too high on average", "By price rule: 11% too low, then 4%, 5% and 6% too high"],
            ["Influencer Intel choosing creators", "13% more views", "Compared with the same planner without its forecast"],
            ["Paying a quarter first, then leaning to the winners", "5% more later views", "On those creators' next three paid posts"],
            ["Trend Scout choosing creators", "No gain", "So it only suggests a topic and never moves money"]]
MOST = 10            # rows in the creators table; the rest are grouped, as in the app


def text(x, y, w, h, s, size=20, color=INK, serif=False, bold=False, align="l"):
    return {"kind": "text", "x": x, "y": y, "w": w, "h": h, "text": str(s), "size": size, "color": color, "serif": serif, "bold": bold, "align": align}


def rect(x, y, w, h, color):
    return {"kind": "rect", "x": x, "y": y, "w": w, "h": h, "color": color}


def table(x, y, widths, rows, height=36, size=16, right=()):
    return {"kind": "table", "x": x, "y": y, "widths": widths, "rows": [[str(c) for c in r] for r in rows], "height": height, "size": size, "right": list(right)}


def grouped(lines, most):
    """The largest rows, and one row for everyone else when there are too many to read."""
    if len(lines) <= most:
        return lines
    rest = lines[most - 1:]
    return lines[:most - 1] + [{"id": f"+{len(rest)} more", "topic": "", "spend": sum(q["spend"] for q in rest), "share": sum(q["share"] for q in rest), "risk": sum(q["risk"] for q in rest), "views": sum(q["views"] for q in rest), "rest": True}]


def silk(p, dim=False):
    """The plan as threads: money on the left, one ribbon per creator, simulated results on the right."""
    out, start, F = [], 0.0, p["futures"]
    low, high = log(max(F[2], 1)), log(F[-3])
    for i, q in enumerate(grouped(p["lines"], 12)):
        n, threads = max(3, round(110 * q["share"])), []
        for k in range(n):
            g = start + q["share"] * (k + .5) / n
            views = F[(k * 157 + i * 61) % len(F)]
            y0, y1, y2 = 590 + (g - .5) * 50, 270 + g * 290 + i * 8, 620 - 560 * min(max((log(views) - low) / (high - low), 0), 1)
            threads.append([-10, y0, 190, y0, 270, y1, 520, y1, 850, y1, 900, y2, 1290, y2])
        out.append({"kind": "threads", "color": blend(start + q["share"] / 2), "alpha": .22 if dim else .5, "width": .75, "threads": [[round(v, 1) for v in t] for t in threads]})
        start += q["share"]
    return out


def blend(t):
    stops = [(74, 108, 190), (150, 176, 224), (244, 234, 216), (226, 150, 98), (188, 98, 50)]
    a = min(int(t * 4), 3)
    return "".join(f"{round(x + (y - x) * (t * 4 - a)):02X}" for x, y in zip(stops[a], stops[a + 1]))


def slides(s, p, seen=None):
    out, who = [], s["rules"]["client"]
    w = p["words"]
    from .desk import tally
    cur, views = p["cur"], lambda x: tally(x, p["cur"])
    n, k = len(p["lines"]), p["quoted"]
    prices = "Prices are simulated." if not k else "Prices are quotes entered by the team." if k == n else f"{k} of {n} prices are quotes, the rest simulated."

    def page(title, notes, *items):
        out.append({"bg": PAPER, "title": title, "notes": notes, "items": [text(72, 52, 1136, 92, title, 38, serif=True), *items,
                    text(72, 672, 900, 24, f"Serinva{', for ' + who if who else ''}. {prices} Views are forecasts, not sales.", 12, SOFT), text(1108, 672, 100, 24, len(out) + 1, 12, SOFT, align="r")]})

    out.append({"bg": INK, "title": "The decision", "notes": f"We are asking for a yes to {w['spent']}. In return we promise at least {w['floor']} views. The rest of the deck shows why, and what we do if things go wrong.",
                "items": [*silk(p), text(72, 64, 900, 30, f"Prepared for {who}" if who else "Creator plan", 18, DIM), text(72, 104, 900, 170, f"Approve {w['spent']} for at least {w['floor']} views".replace(" lakh", "\u00a0lakh").replace(" crore", "\u00a0crore"), 58, PALE, serif=True),
                          text(72, 664, 900, 28, p["goal"][:130], 16, DIM)]})

    page("Hold us to one number", f"Say the lower number, not the likely one. {w['floor']} is the number to hold us to. The most likely result is {w['mid']}. Results above {w['high']} are possible, about 1 time in 10.",
         text(66, 160, 620, 190, w["floor"], 120, serif=True), text(72, 350, 560, 64, "views, at the least. In tests, plans reached their number 92% of the time.", 20, SOFT),
         table(720, 176, [300, 188], [["", ""], ["Most likely", w["mid"]], ["1 time in 10, more than", w["high"]], ["Money used", w["spent"]], ["Money left with you", p["left_words"]], ["Creators", n]], 58, 20, [1]),
         text(72, 560, 1136, 60, "The client's rules: " + "; ".join(p["rules"]) + "." if p["rules"] else "No special client rules were set for this plan.", 18, SOFT))

    watch = max(p["lines"], key=lambda q: q["risk"])
    row = lambda q: [q["id"], "smaller creators", rupees(q["spend"], cur), f"{q['share']:.0%}", f"{q['risk']}%", "", ""] if q.get("rest") else [q["id"], q["topic"].capitalize(), q["pay"], f"{q['share']:.0%}", f"{q['risk']}%", q["mid"], q["each"]]
    page(f"{w['spent']} goes to {n} creator{'s' * (n > 1)}, and {watch['id']} is the one to watch", "Read the first two rows, then compare share of money with share of risk. If a creator's risk is much larger than their money, that is the one to watch.",
         table(72, 148, [130, 276, 160, 120, 120, 170, 160], [["Creator", "Videos about", "Payment", "Of money", "Of risk", "Likely views", "Per 1,000 views"]] + [row(q) for q in grouped(p["lines"], MOST)], 42, 16, [2, 3, 4, 5, 6]),
         text(72, 612, 1136, 44, p["kept"] or "Every creator is shown as a code. The app keeps the full list.", 15, SOFT))

    a_ = p["audit"]
    page(f"Only {p['split']['up']} is paid up front", "This is the safety catch. Most of the money waits for proof, so a hidden ad label or a dead video costs us far less.",
         table(72, 160, [300, 220, 616], [["Money", "How much", "When it moves"], ["Up front", p["split"]["up"], "When a creator agrees" + (" and has sent their viewer-age report" if a_["waits"] else "")], ["Staged", p["split"]["later"], f"After the ad label passes {p['law']} rules and the views are confirmed at seven days"],
                                           ["Waiting for proof", a_["waits"] or "Nothing", f"{a_['waiting']} creators must show who watches them" if a_["waits"] else "No creator needs extra proof"], ["Left with you", p["left_words"], p["kept"] or "The plan uses the budget"]], 72, 18, [1]),
         text(72, 560, 1136, 60, p["note"] or "The staged part leans towards whoever does best on the first post. In our sealed test that brought 5% more later views.", 18, SOFT))

    F = p["futures"]
    chance = lambda v: round(100 * sum(f >= v for f in F) / len(F))
    marks = sorted({float(f"{p['floor']:.2g}"), float(f"{p['mid'] * .8:.2g}"), float(f"{p['mid']:.2g}"), float(f"{p['mid'] * 1.3:.2g}"), float(f"{p['high']:.2g}")})
    bars = [i for k, v in enumerate(marks) for i in (text(72, 172 + k * 78, 210, 40, views(v), 26, serif=True), rect(290, 180 + k * 78, 760, 24, "EAE7E0"), rect(290, 180 + k * 78, max(7.6 * chance(v), 2), 24, BLUE),
                                                      text(1068, 176 + k * 78, 140, 34, f"{chance(v)} in 100", 20, align="r"))]
    page(f"{chance(p['floor'])} times in 100, the plan reaches the promise", "Pick the row your boss cares about. These odds come from 2,000 simulated results of this exact plan. The bottom of the range was tested most; treat the high end as a guide.",
         *bars, text(72, 590, 1136, 50, "Chance of reaching at least this many views, from 2,000 simulated results of this plan.", 17, SOFT))

    page(f"{len(p['problems'])} risks, and what we do about each", "Do not hide this slide. It shows the problems were found before the money was spent.",
         table(72, 148, [250, 256, 630], [["Problem", "How big", "What we do about it"]] + [[x["what"], x["size"], x["answer"]] for x in p["problems"][:7]], 64, 15))

    P = p["curve"]
    if len(P) > 1:
        top, X = max(q["mid"] for q in P) * 1.08, lambda b: 150 + 640 * (b - P[0]["budget"]) / (P[-1]["budget"] - P[0]["budget"])
        Y = lambda v: 560 - 380 * v / top
        now = next(q for q in P if q["now"])
        more = next((q for q in P if q["budget"] > now["budget"]), None)
        gain = more and f"Going from {now['words']} to {more['words']} raises the promise from {views(now['floor'])} to {views(more['floor'])} views."
        page(f"{rupees(more['budget'] - now['budget'], cur)} more would lift the promise by {views(more['floor'] - now['floor'])} views" if more and more["floor"] > now["floor"] * 1.01 else "A little more money would not buy a better promise", f"{gain or ''} Past some point there are no more suitable creators at a fair price, and the plan hands money back.",
             rect(150, 560, 640, 1, LINE), {"kind": "line", "points": [[X(q["budget"]), Y(q["mid"])] for q in P], "color": "A9B7D8", "width": 2}, {"kind": "line", "points": [[X(q["budget"]), Y(q["floor"])] for q in P], "color": BLUE, "width": 3.5},
             rect(X(now["budget"]) - .75, 180, 1.5, 380, COPPER), text(X(now["budget"]) + 10, 176, 150, 26, "This plan", 15, COPPER, bold=True), text(80, 572, 140, 24, P[0]["words"], 14, SOFT, align="c"), text(710, 572, 160, 24, P[-1]["words"], 14, SOFT, align="c"),
             text(150, 606, 640, 26, "Dark line: at least. Pale line: most likely", 14, SOFT),
             table(850, 176, [130, 114, 114], [["Budget", "At least", "Likely"]] + [[q["words"], views(q["floor"]), views(q["mid"])] for q in P], 44, 14, [1, 2]))

    stopped = a_["stopped"]
    page(f"We refused {len(stopped)} creator{'s' * (len(stopped) > 1)} the forecast wanted" if stopped else "We checked everyone, and refused nobody", "The forecast alone wanted these creators. The Auditor said no. This is where the system gives up views to protect the brand.",
         table(72, 160, [140, 180, 816], [["Creator", "Payment", "Why not"]] + [[x["id"], x["spend"], x["why"][0].upper() + x["why"][1:]] for x in stopped[:6]], 62, 16, [1]) if stopped else
         text(72, 180, 1000, 120, "The Auditor checked every creator the forecast wanted and found no reason to stop a payment.", 28, serif=True))

    page("Famous creators bring fewer views for the same money", "Followers show fame, not views. Ask which row your current agency can fill in.",
         table(72, 160, [430, 353, 353], [["", "Picking the most followed", "This plan"], ["What decides", "Follower count", "Views the next post is likely to get"], ["Views in tests, same money", "The starting point", "1.3 to 2.5 times as many"], ["Audience age", "Usually assumed", "Checked, and payment held when unsure"],
                                          ["A number to hold it to", "None", f"At least {w['floor']}"], ["Bought followers", "Rewarded", "Do not affect who gets paid"]], 60, 18), 
         text(72, 560, 1136, 60, "Tested on 560 campaigns under four different price rules. The size of the gain depends on how creators price themselves.", 17, SOFT))

    page("Tested on creators the model had never seen", "The key point: these creators were locked away while the method was built. An earlier version had been scored on them once, so this was a second look. We also publish what did not work.", table(72, 160, [440, 260, 436], EVIDENCE, 58, 16),
         text(72, 584, 1136, 50, "Real YouTube posts from 2019 and earlier, from the open YouNiverse dataset. Creators are shown as codes.", 17, SOFT))

    limits = [["Limit", "What it means for you"], ["Views, not sales", "Give each creator their own order code, so sales can be counted."], ["The posts are from 2019", "The method carries over; the figures must be refreshed with this year's posts before real money moves."],
              ["Prices are simulated" if not k else f"{n - k} of {n} prices are still simulated" if k < n else "Quotes can still change", "Type in each real quote. The plan reworks itself."], ["Viewer ages are judged from video titles by an AI", "Nobody has checked them against real ages, which is why some payments wait for proof."]]
    if p["rules"]:
        limits.append(["The client's rules", "Our tests did not cover plans with these rules, so treat the promise with more care."])
    page("What we cannot promise", "Say these before you are asked. It makes every other number easier to believe.", table(72, 160, [420, 716], limits, 72, 18))

    held = sum(bool(q["hold"]) for q in p["lines"])
    page("Say yes today, and nothing is paid until the checks pass", "End by asking for the decision. The first step costs nothing.",
         table(72, 160, [70, 640, 426], [["", "Step", "Who"], ["1", f"Approve {w['spent']}", "You"], ["2", "Get real quotes and rerun the plan", "Campaign manager"], ["3", f"Collect proof from {held} creator{'s' * (held != 1)}" if held else "Confirm each creator's audience", "Creators"],
                                         ["4", f"Pay {p['split']['up']}, then release the rest as checks pass", "Finance"], ["5", f"Compare real views with {w['floor']}, and shift the next budget", "Campaign manager"]], 68, 20))

    if seen:
        page("The promise held" if seen["floor_held"] else "The promise fell short", "Show this whether we were right or wrong.", text(66, 160, 620, 190, seen["total_words"], 120, serif=True),
             text(72, 350, 560, 64, f"real views. We had promised at least {w['floor']}.", 20, SOFT),
             table(720, 176, [340, 148], [["Same money, other ways", "Views"], ["This plan", seen["total_words"]]] + [[r["name"], r["words"]] for r in seen["rivals"]], 70, 18, [1]))
    return {"slides": out, "file": "Creator plan" + (f" for {who}" if who else "")}


def rupees(x, cur="₹"):
    from .language import cash
    return cash(x, cur)


# ---------- PowerPoint ----------
E = 9525                                        # one page pixel in PowerPoint units
NS = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
emu = lambda v: round(v * E)
fill = lambda c, a=1: f'<a:solidFill><a:srgbClr val="{c}">' + (f'<a:alpha val="{round(a * 100000)}"/>' if a < 1 else "") + "</a:srgbClr></a:solidFill>"
box = lambda i, tag="a": f'<{tag}:xfrm><a:off x="{emu(i["x"])}" y="{emu(i["y"])}"/><a:ext cx="{emu(i["w"])}" cy="{emu(i["h"])}"/></{tag}:xfrm>'


def _words(s, size, color, serif=False, bold=False, align="l"):
    face = "Garamond" if serif else "Arial"
    return (f'<a:p><a:pPr algn="{dict(l="l", r="r", c="ctr")[align]}"/><a:r><a:rPr lang="en-IN" sz="{round(size * 75)}" b="{int(bold)}">{fill(color)}<a:latin typeface="{face}"/><a:cs typeface="{face}"/></a:rPr>'
            f"<a:t>{escape(s)}</a:t></a:r></a:p>")


def _shape(k, i):
    head = lambda name, more="": f'<p:sp><p:nvSpPr><p:cNvPr id="{k}" name="{name} {k}"/><p:cNvSpPr{more}/><p:nvPr/></p:nvSpPr>'
    if i["kind"] == "text":
        return head("Text", ' txBox="1"') + f'<p:spPr>{box(i)}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr><p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0"><a:noAutofit/></a:bodyPr><a:lstStyle/>' \
            + _words(i["text"], i["size"], i["color"], i["serif"], i["bold"], i["align"]) + "</p:txBody></p:sp>"
    if i["kind"] == "rect":
        return head("Bar") + f'<p:spPr>{box(i)}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{fill(i["color"])}<a:ln><a:noFill/></a:ln></p:spPr></p:sp>'
    if i["kind"] in ("line", "threads"):
        pt = lambda x, y: f'<a:pt x="{emu(x)}" y="{emu(y)}"/>'
        if i["kind"] == "line":
            path = f'<a:moveTo>{pt(*i["points"][0])}</a:moveTo>' + "".join(f"<a:lnTo>{pt(*q)}</a:lnTo>" for q in i["points"][1:])
        else:
            path = "".join(f"<a:moveTo>{pt(*t[:2])}</a:moveTo><a:cubicBezTo>{pt(*t[2:4])}{pt(*t[4:6])}{pt(*t[6:8])}</a:cubicBezTo><a:cubicBezTo>{pt(*t[8:10])}{pt(*t[10:12])}{pt(*t[12:14])}</a:cubicBezTo>" for t in i["threads"])
        full = {"x": 0, "y": 0, "w": 1280, "h": 720}
        return head("Line") + f'<p:spPr>{box(full)}<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/><a:rect l="0" t="0" r="r" b="b"/><a:pathLst><a:path w="{emu(1280)}" h="{emu(720)}" fill="none">{path}</a:path></a:pathLst></a:custGeom>' \
            f'<a:noFill/><a:ln w="{emu(i["width"])}">{fill(i["color"], i.get("alpha", 1))}<a:round/></a:ln></p:spPr></p:sp>'
    edge = "".join(f'<a:{s} w="0"><a:noFill/></a:{s}>' for s in ("lnL", "lnR", "lnT"))
    cell = lambda t, c, first: '<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>' + _words(t, i["size"] - first, SOFT if first else INK, align="r" if c in i["right"] else "l") \
        + f'</a:txBody><a:tcPr marL="{0 if c == 0 else 95250}" marR="{95250}" marT="28575" marB="28575" anchor="ctr">{edge}<a:lnB w="{19050 if first else 6350}">{fill(INK if first else LINE)}</a:lnB><a:noFill/></a:tcPr></a:tc>'
    rows = "".join(f'<a:tr h="{emu(i["height"] if r else 32)}">' + "".join(cell(t, c, not r) for c, t in enumerate(row)) + "</a:tr>" for r, row in enumerate(i["rows"]))
    size = {"x": i["x"], "y": i["y"], "w": sum(i["widths"]), "h": 32 + i["height"] * (len(i["rows"]) - 1)}
    return f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{k}" name="Table {k}"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>{box(size, "p")}' \
        f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblPr firstRow="1"/><a:tblGrid>' + "".join(f'<a:gridCol w="{emu(w)}"/>' for w in i["widths"]) + f"</a:tblGrid>{rows}</a:tbl></a:graphicData></a:graphic></p:graphicFrame>"


def pptx(d):
    tree = lambda inner: f'<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>{inner}</p:spTree>'
    rels = lambda *r: '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(f'<Relationship Id="rId{n}" Type="{REL}{t}" Target="{to}"/>' for n, (t, to) in enumerate(r, 1)) + "</Relationships>"
    paint = lambda c: f"<p:bg><p:bgPr>{fill(c)}<a:effectLst/></p:bgPr></p:bg>"
    colours = "".join(f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>' for k, v in dict(dk1=INK, lt1="FFFFFF", dk2=BLUE, lt2=PAPER, accent1=BLUE, accent2=COPPER, accent3="96B0E0", accent4="E29662", accent5=SOFT, accent6=LINE, hlink=BLUE, folHlink=SOFT).items())
    three = lambda x: x * 3
    theme = f'<a:theme {NS.split(" xmlns:r")[0]} name="Silk"><a:themeElements><a:clrScheme name="Silk">{colours}</a:clrScheme><a:fontScheme name="Silk"><a:majorFont><a:latin typeface="Garamond"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont><a:minorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme>' \
        f'<a:fmtScheme name="Silk"><a:fillStyleLst>{three(chr(60) + "a:solidFill><a:schemeClr val=" + chr(34) + "phClr" + chr(34) + "/></a:solidFill>")}</a:fillStyleLst><a:lnStyleLst>{three("<a:ln><a:solidFill><a:schemeClr val=" + chr(34) + "phClr" + chr(34) + "/></a:solidFill></a:ln>")}</a:lnStyleLst>' \
        f'<a:effectStyleLst>{three("<a:effectStyle><a:effectLst/></a:effectStyle>")}</a:effectStyleLst><a:bgFillStyleLst>{three("<a:solidFill><a:schemeClr val=" + chr(34) + "phClr" + chr(34) + "/></a:solidFill>")}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>'
    cmap = '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
    N = range(1, len(d["slides"]) + 1)
    kinds = {"presentation": "presentation.main", "slideMasters/slideMaster1": "slideMaster", "slideLayouts/slideLayout1": "slideLayout", "notesMasters/notesMaster1": "notesMaster"} | {f"slides/slide{n}": "slide" for n in N} | {f"notesSlides/notesSlide{n}": "notesSlide" for n in N}
    f = {"[Content_Types].xml": '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
         + "".join(f'<Override PartName="/ppt/{k}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.{v}+xml"/>' for k, v in kinds.items())
         + "".join(f'<Override PartName="/ppt/theme/theme{n}.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>' for n in (1, 2)) + "</Types>",
         "_rels/.rels": rels(("officeDocument", "ppt/presentation.xml")),
         "ppt/presentation.xml": f'<p:presentation {NS}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:notesMasterIdLst><p:notesMasterId r:id="rId2"/></p:notesMasterIdLst><p:sldIdLst>' + "".join(f'<p:sldId id="{255 + n}" r:id="rId{n + 2}"/>' for n in N)
         + f'</p:sldIdLst><p:sldSz cx="{emu(1280)}" cy="{emu(720)}"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>',
         "ppt/_rels/presentation.xml.rels": rels(("slideMaster", "slideMasters/slideMaster1.xml"), ("notesMaster", "notesMasters/notesMaster1.xml"), *(("slide", f"slides/slide{n}.xml") for n in N), ("theme", "theme/theme1.xml")),
         "ppt/theme/theme1.xml": theme, "ppt/theme/theme2.xml": theme,
         "ppt/slideMasters/slideMaster1.xml": f'<p:sldMaster {NS}><p:cSld>{paint(PAPER)}{tree("")}</p:cSld>{cmap}<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>',
         "ppt/slideMasters/_rels/slideMaster1.xml.rels": rels(("slideLayout", "../slideLayouts/slideLayout1.xml"), ("theme", "../theme/theme1.xml")),
         "ppt/slideLayouts/slideLayout1.xml": f'<p:sldLayout {NS} type="blank"><p:cSld name="Blank">{tree("")}</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>',
         "ppt/slideLayouts/_rels/slideLayout1.xml.rels": rels(("slideMaster", "../slideMasters/slideMaster1.xml")),
         "ppt/notesMasters/notesMaster1.xml": f'<p:notesMaster {NS}><p:cSld>{paint("FFFFFF")}{tree("")}</p:cSld>{cmap}</p:notesMaster>', "ppt/notesMasters/_rels/notesMaster1.xml.rels": rels(("theme", "../theme/theme2.xml"))}
    for n, page in zip(N, d["slides"]):
        f[f"ppt/slides/slide{n}.xml"] = f'<p:sld {NS}><p:cSld>{paint(page["bg"])}{tree("".join(_shape(k, i) for k, i in enumerate(page["items"], 2)))}</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
        f[f"ppt/slides/_rels/slide{n}.xml.rels"] = rels(("slideLayout", "../slideLayouts/slideLayout1.xml"), ("notesSlide", f"../notesSlides/notesSlide{n}.xml"))
        thumb = '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Slide"/><p:cNvSpPr><a:spLocks noGrp="1" noRot="1" noChangeAspect="1"/></p:cNvSpPr><p:nvPr><p:ph type="sldImg"/></p:nvPr></p:nvSpPr><p:spPr><a:xfrm><a:off x="685800" y="1143000"/><a:ext cx="5486400" cy="3086100"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:sp>'
        say = '<p:sp><p:nvSpPr><p:cNvPr id="3" name="Notes"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr><p:spPr><a:xfrm><a:off x="685800" y="4400550"/><a:ext cx="5486400" cy="3600450"/></a:xfrm></p:spPr><p:txBody><a:bodyPr/><a:lstStyle/>' + _words(page["notes"], 16, INK) + "</p:txBody></p:sp>"
        f[f"ppt/notesSlides/notesSlide{n}.xml"] = f'<p:notes {NS}><p:cSld>{tree(thumb + say)}</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>'
        f[f"ppt/notesSlides/_rels/notesSlide{n}.xml.rels"] = rels(("notesMaster", "../notesMasters/notesMaster1.xml"), ("slide", f"../slides/slide{n}.xml"))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, xml in f.items():
            z.writestr(name, '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + xml)
    return out.getvalue()
