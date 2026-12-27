"""Reads any product brief: what is sold, whose videos suit it, whose do not, and whether YouTube creators are the right tool at all.
A product we know uses our own list. Anything else is placed by its words, using the topic space learned from past titles."""
import re

import numpy as np

from .audience import product_audience
from .language import read_budget
from .niches import NAMES, RE

MIN_FIT = .5          # below this a creator is never offered, however cheap their views
SLOPE, HALF = 14.7, .345      # share of videos -> chance a person would call the channel "about this", fitted on 224 labelled creators
AVOID = .25           # this much of a subject we must avoid rules a creator out
BLOCKED = {"kids", "news", "guns", "faith", "mystery"}       # never next to a brand unless the product is about it
P = lambda **k: k
# name, words in the brief, how well each subject suits it (1 = its buyers watch exactly this), subjects to avoid, usual buyers
PRODUCTS = (
    ("dating app", r"\bdating\b|matrimon|matchmak|\btinder\b|\bbumble\b", P(relationships=1, lifestyle=.9, entertainment=.75, comedy=.7, fashion=.6, travel=.6, beauty=.5, fitness=.5),
     {"gaming", "tech", "phones", "software", "parenting", "machines"}, "adults_only"),
    ("children's product", r"\bkids?\b|\bchild(?:ren)?\b", P(parenting=1, home=.5), {"gaming"}, "adults"),      # parents buy, so parents are who we reach
    ("films and streaming", r"streaming (?:service|platform|app)|\bott\b|\bmovies?\b|\bfilms?\b|web series|tv show", P(film=1, entertainment=.8, comedy=.7), {"kids"}, "everyone"),
    ("personal finance", r"crypto|bitcoin|financ|mutual fund|invest|\bbank|\bloans?\b|credit card|insurance|\btax\b|savings?\b|trading|demat|\bupi\b|wallet|budgeting", P(money=1, career=.75), {"gaming"}, "adults"),
    ("smartphone", r"smart ?phone|\bphones?\b|\bmobile\b(?! app|.*\bgames?\b)|iphone|android", P(phones=1, tech=.9, photo=.6, software=.55), {"gaming"}, "everyone"),
    ("computer or gadget", r"laptop|computer|ear ?buds?|headphone|smart ?watch|gadget|charger|power ?bank|\btv\b|tablet|speaker|router|keyboard", P(tech=1, phones=.9, software=.6, photo=.6, gaming=.4), set(), "everyone"),
    ("camera", r"camera|(?<!contact )\blens\b|tripod|drone", P(photo=1, tech=.7, travel=.6, phones=.5), {"gaming"}, "everyone"),
    ("video game", r"\bgam(?:e|es|ing)\b|console|esports|controller", P(gaming=1, entertainment=.4), set(), "everyone"),
    ("stationery", r"stationery|notebook|\bpens?\b|pencil|planner|highlighter|diary", P(study=1, art=.65, books=.6, diy=.5, language=.5, career=.4, lifestyle=.4), {"gaming"}, "students"),
    ("course or exam help", r"\bcours(?:e|es)\b|spoken english|language app|coaching|\bexams?\b|ed-?tech|learning|tuition|\bschool\b(?! bag)|test prep", P(study=1, language=.8, science=.7, career=.7, books=.6, software=.5), {"gaming"}, "students"),
    ("books", r"\bbooks?\b|novel|audiobook|\be-?reader", P(books=1, study=.6, art=.4), {"gaming"}, "everyone"),
    ("sun and skin care", r"sun ?screen|\bspf\b|skin ?care|face ?wash|serum|moisturi[sz]er|\bacne\b", P(beauty=1, hair=.6, fashion=.55, lifestyle=.55, health=.5), {"gaming"}, "everyone"),
    ("make-up", r"make-?up|contact lens(?:es)?|lipstick|kajal|mascara|beauty|cosmetic|nail polish|perfume|deodorant", P(beauty=1, hair=.65, fashion=.65, lifestyle=.5), {"gaming"}, "everyone"),
    ("hair care", r"shampoo|\bhair|conditioner", P(hair=1, beauty=.75, fashion=.45, lifestyle=.45), {"gaming"}, "everyone"),
    ("fashion", r"saree|kurta|sneaker|\bshoes?\b|t-?shirt|fashion|cloth(?:es|ing)|jewell?ery|handbag|\bbags?\b|\bwatch(?:es)?\b|\bjeans\b|lingerie|apparel", P(fashion=1, beauty=.65, lifestyle=.6, hair=.5), {"gaming"}, "everyone"),
    ("fitness", r"protein|\bgym\b|fitness|yoga|supplement|whey|treadmill|dumbbell", P(fitness=1, health=.8, sports=.5, food=.4), {"gaming"}, "everyone"),
    ("health", r"vitamin|wellness|therapy|meditation|mental health|condoms?|sexual wellness|organic|ayurved", P(health=1, fitness=.8, food=.5, lifestyle=.5), {"gaming"}, "everyone"),
    ("baby care", r"\bbaby\b|diaper|toddler|stroller|newborn", P(parenting=1, home=.5), {"gaming"}, "adults"),
    ("toys", r"\btoys?\b|\bdolls?\b|board game|puzzle", P(parenting=1, kids=.8, diy=.4), set(), "everyone"),
    ("travel", r"hotel|travel|\bflights?\b|luggage|\btrips?\b|holiday|resort|suitcase", P(travel=1, lifestyle=.55, outdoors=.6, photo=.45), {"gaming"}, "everyone"),
    ("pet care", r"\bpets?\b|\bdogs?\b|\bcats?\b|puppy", P(pets=1), {"gaming"}, "everyone"),
    ("cars and bikes", r"\bcars?\b|motor ?(?:cycle|bike)|scooter|\btyres?\b|\bev\b|engine oil|\bsuv\b|helmet", P(cars=1, tech=.4), {"gaming"}, "adults"),
    ("home", r"furniture|mattress|\bpaint\b|kitchen|cookware|cleaner|detergent|home decor|\bfridge|air (?:purifier|conditioner)|vacuum", P(home=1, diy=.6, food=.55, parenting=.6, lifestyle=.4), {"gaming"}, "everyone"),
    ("food or drink", r"\btea\b|coffee|bakery|\bcakes?\b|bread|snack|chocolate|biscuit|noodle|juice|\bfood|masala|\bwater\b|\bdrinks?\b|whisk[e]?y|\bbeer\b|\bwine\b|restaurant", P(food=1, health=.5, lifestyle=.5, home=.5, travel=.45), {"gaming"}, "everyone"),
    ("music", r"\bmusic\b|guitar|piano|\bsongs?\b|\balbum\b", P(music=1, dance=.6, entertainment=.4), {"gaming"}, "everyone"),
    ("sports gear", r"cricket|football|badminton|tennis|\bsports?\b|jersey", P(sports=1, fitness=.65), {"gaming"}, "everyone"),
    ("work software", r"software|\bsaas\b|website builder|\bvpn\b|web hosting|productivity app", P(software=1, tech=.8, career=.75, study=.5), {"gaming"}, "everyone"))
_NATIONAL = re.compile(r"across india|pan.?india|nation(?:al|wide)|all over|online|d2c|\bships?\b|deliver(?:s|y|ing)? (?:across|anywhere|all)|\bchain\b|\bbrand\b|e-?commerce|\bapp\b", re.I)
_LOCAL = re.compile(r"neighbou?rhood|\blocal(?:ity)?\b|near (?:me|by)|nearby|\bcolony\b|single (?:shop|store|outlet|location)|(?:one|only) (?:shop|store|outlet|location|branch)|corner (?:shop|store)|\bkirana\b|my (?:shop|store|salon|clinic|cafe|café|restaurant|bakery|gym)|walk-?ins?", re.I)
_ONE_PLACE = re.compile(r"\b(?:bakery|salon|clinic|dentist|caf[eé]|restaurant|dhaba|boutique|play ?school|tuition cent(?:re|er)|showroom|hardware store|car wash|parlou?r|photography studio|banquet hall|garage)\b", re.I)      # one place unless the brief says otherwise
_SERVICE = re.compile(r"\b(?:plumb(?:er|ers|ing)|electricians?|carpenters?|pest control|packers (?:and|&) movers|laundry service|dry clean(?:er|ers|ing)|tailors?|cater(?:er|ers|ing)|home tutors?|driving school|mechanic|(?:car|bike|ac|phone|mobile|laptop) (?:repairs?|servicing))\b", re.I)
_NEAR = re.compile(r"\b[Nn]ear (?!Diwali|Holi|Christmas|Eid|Navratri|Durga|New Year|Valentine|January|February|March|April|May|June|July|August|September|October|November|December)[A-Z]")      # "near Andheri"
# Indian law bans advertising these to the public: Online Gaming Act 2025 s.6, COTPA 2003 s.5, e-cigarettes Act 2019 s.4,
# Infant Milk Substitutes Act 1992 s.3, Drugs and Magic Remedies Act 1954 s.3, and Drugs Rules for prescription medicines
_BANNED = (("real-money games", re.compile(r"\b(?:sports?|online|cricket|football|ipl) betting\b|\bbetting (?:apps?|sites?|websites?|platforms?|compan(?:y|ies)|games?|brands?|exchange)\b|\bbookmakers?\b|\bgambling\b|\bcasinos?\b|\brummy\b|\bpoker\b|teen ?patti|\bsatta\b|fantasy (?:sports?|cricket|football|league)|real.money (?:gam|app)|\bcash games?\b", re.I)),
           ("tobacco", re.compile(r"\btobacco\b|cigarettes?\b(?! lighter)|\bcigars?\b|\bbidis?\b|\bgutk?ha\b|\bkhaini\b", re.I)),
           ("vapes", re.compile(r"\bvap(?:e|es|ing)\b|e-?cigarettes?\b", re.I)))
_MEDICAL = (("infant milk, baby food and feeding bottles", re.compile(r"\b(?:baby|infant) (?:formula|milk|foods?|cereals?)\b|\bformula milk\b|feeding bottles?\b", re.I)),
            ("cures for serious illnesses", re.compile(r"\b(?:cures?|reverses?)\b.*\b(?:diabet\w+|cancer|arthritis|asthma|epilepsy|obesity|infertility|impotence|blood pressure)\b|\b(?:diabet\w+|cancer|arthritis|asthma|epilepsy|obesity|infertility|impotence|blood pressure) cures?\b", re.I)),
            ("prescription medicines without government permission", re.compile(r"\bprescription (?:\w+ )?(?:pills?|drugs?|medicines?|medications?|tablets?)\b", re.I)))
_AGAINST = re.compile(r"\b(?:quit|stop|leave|anti|against|avoid|no|not|without|never|awareness|de-?addiction)\b|tobacco.free|smoke.free", re.I)      # "quit smoking app", "no casino creators"
_TRADE = re.compile(r"industrial|machinery|\bcnc\b|\blathe\b|boilers?\b|\bpumps?\b.*(?:plant|factory)|hydraulic|wholesale|bulk (?:supply|orders?)|\boem\b|\bb2b\b|\btender\b|excavator|forklift|steel (?:pipes?|coils?)|raw materials?|conveyor|procurement|\benterprise\b|(?:for|to) (?:hr|factories|hospitals|manufacturers|distributors|retailers|law firms)\b|chemical (?:plant|supply)", re.I)
_COMMON = set("a an and are as at be budget brand brands buy campaign creators creator for from i in is it lakh lakhs crore crores launch launching my need new of on our people product products promote promoting "
              "sell selling students college adults young kids users india indian the to views want we with who youtube youtubers influencer influencers marketing company best good make get online app apps month "
              "something anything thing things stuff exciting amazing awesome great cool fun nice big more most know everyone everybody anyone help me us spend idea startup business next very really".split())


def banned(text):
    """What Indian law forbids anyone to advertise, if this brief sells it, or None."""
    return next((name for name, r in (_MEDICAL if _AGAINST.search(text) else _BANNED + _MEDICAL) if r.search(text)), None)


def unsuited(text):
    """Why YouTube creators are the wrong tool for this brief, or None."""
    if _TRADE.search(text):
        return "trade", ("This sells to a small number of business buyers, not to the public. YouTube creators charge for a mass audience, and almost none of those viewers buy this. "
                         "Trade shows, trade publications and direct outreach to buyers would use the money better.")
    if not _NATIONAL.search(text) and any(r.search(text) for r in (_LOCAL, _ONE_PLACE, _SERVICE, _NEAR)):
        return "local", ("This serves one area, but a YouTube creator's viewers are spread across the country and beyond, so nearly all of the money would reach people who cannot visit. "
                         "Local search listings, area-targeted ads and neighbourhood groups suit it better. If you deliver nationally, tell me and I will plan it.")
    return None


# figures of speech that name the buyers or the budget, not the product: "uni kids", "wallet says 8 lakh", "we cooked up"
_ASIDE = re.compile(r"\b(?:uni|university|college|campus|hostel|gen ?z) kids\b|\bwallet\b(?=\W*(?:says|has|holds|is|of)?\W*[₹$€£\d])|\bcook(?:ed|ing)? up\b|\bin the kitty\b", re.I)


def placed(text, words):
    """(how well each subject suits an unlisted product, its place in topic space), from the words of the brief. None when nothing is recognised."""
    said = [w.strip("'") for w in re.findall(r"[a-z][a-z']{2,}", text.lower()) if w not in _COMMON]
    want = {n: 1. for n, r in RE.items() if r.search(" ".join(said))}
    rows = [words["at"][w] for w in said if w in words["at"]]
    vec = None
    if rows:
        vec = words["vec"][rows].sum(0).astype(float)
        vec /= np.linalg.norm(vec) + 1e-9
        prof = np.maximum(vec @ words["coef"].T + words["bias"], 0) ** 2
        prof /= prof.sum() + 1e-9
        if prof.max() >= .15:
            want |= {NAMES[i]: max(want.get(NAMES[i], 0), round(float(prof[i] / prof.max()), 2)) for i in np.flatnonzero(prof >= .5 * prof.max()) if NAMES[i] not in BLOCKED - {"faith"}}
    return (want, vec) if want else None


def read(text, words, budget=None, product=None):
    b = {"goal": text, "budget": budget or read_budget(text), "product": None, "want": {}, "avoid": set(), "vec": None, "refuse": unsuited(text)}
    group, legal = product_audience(text)
    said = _ASIDE.sub(" ", text)
    known = next((p for p in PRODUCTS if p[0] == product or not product and re.search(p[1], said, re.I)), None)      # product: named earlier by the reader
    if known:
        b |= {"product": known[0], "want": known[2], "avoid": known[3]}
        group = known[4] if group == "everyone" else group
    elif got := placed(said, words):
        b |= {"product": "unlisted", "want": got[0], "vec": got[1]}
    b["avoid"] = (set(b["avoid"]) | BLOCKED) - set(b["want"])
    return b | {"group": group, "legal": legal}


def fit(b, profile, vecs):
    """Relevance 0 to 1 for every creator, and the reason a creator is ruled out ('' when not).
    profile: share of each creator's past videos on each subject. For an unlisted product, closeness to the brief's own words counts equally."""
    w = np.array([b["want"].get(n, 0) for n in NAMES])
    on = profile[:, w >= .5].sum(1)
    score = 1 / (1 + np.exp(-SLOPE * (on - HALF))) * (profile[:, w >= .5] @ w[w >= .5]) / np.maximum(on, 1e-9)      # about this subject x how well the subject suits
    if b["vec"] is not None:
        near = np.clip((vecs @ b["vec"] / (np.linalg.norm(vecs, axis=1) + 1e-9) - .1) / .4, 0, 1)
        score = np.sqrt(score * near)
    bad = profile[:, [NAMES.index(n) for n in sorted(b["avoid"])]]
    worst = bad.argmax(1)
    names = sorted(b["avoid"])
    why = [f"{bad[i, worst[i]]:.0%} of their videos are about {names[worst[i]]}" if bad[i, worst[i]] >= AVOID else
           "their videos are mostly about other things" if score[i] < MIN_FIT else "" for i in range(len(score))]
    return score, why
