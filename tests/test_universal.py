"""Any product, any budget: the right creators, a sensible roster, and an honest no."""
import json
import re
from pathlib import Path

import numpy as np
import pytest

from app import brief, roster
from app.market import answer, data

WEEK = 17995
DATA = Path(__file__).resolve().parent.parent / "app" / "data"


def ask(text):
    return answer(text, WEEK, sims=300)


def share(r, *subjects):
    return sum(x["spend"] for x in r["lines"] if x["top"][0][0] in subjects) / r["spent"]


@pytest.mark.parametrize("text, off", [
    ("A dating app, ₹10,00,000", ("tech", "phones", "software", "gaming", "kids")), ("College stationery, ₹50,000", ("tech", "phones", "gaming", "beauty")),
    ("Sunscreen for college students, ₹10,00,000", ("tech", "phones", "gaming", "music")), ("A personal finance app, ₹50 lakh", ("gaming", "beauty", "film")),
    ("A consumer smartphone, ₹2 crore", ("beauty", "parenting", "film", "gaming")), ("A new streaming service, ₹1 crore", ("gaming", "tech"))])
def test_no_money_goes_off_subject(text, off):
    r = ask(text)
    assert r["status"] == "plan" and share(r, *off) == 0
    assert min(x["fit"] for x in r["lines"]) >= brief.MIN_FIT


@pytest.mark.parametrize("text", ["A single neighbourhood bakery, ₹40,000", "Biryani restaurant in Koramangala, my only outlet, ₹60,000", "CNC machinery for factories, ₹20 lakh", "HR software, sold to HR teams, enterprise, ₹8 lakh"])
def test_refuses_what_creators_cannot_help(text):
    r = ask(text)
    assert r["status"] == "refused" and "lines" not in r and r["left"] == r["budget"]


@pytest.mark.parametrize("text", ["Online bakery chain that delivers across India, ₹5 lakh", "Industry-leading running shoes, ₹5 lakh", "A salon booking app, ₹5 lakh"])
def test_does_not_refuse_national_products(text):
    assert ask(text)["status"] == "plan"


def test_asks_rather_than_guesses():
    assert ask("Zorblax flurbs, ₹4 lakh")["status"] == "ask"
    assert "budget" in ask("A dating app")["said"]


def test_roster_grows_with_the_budget_and_money_adds_up():
    sizes = []
    for b in ("₹25,000", "₹2 lakh", "₹10 lakh", "₹50 lakh", "₹5 crore"):
        r = ask(f"Lipstick, {b}")
        spent = sum(x["price"] * x["posts"] for x in r["lines"])
        assert spent == pytest.approx(r["spent"]) and r["spent"] + r["left"] == pytest.approx(r["budget"]) and spent <= r["budget"]
        assert all(1 <= x["posts"] <= 4 and x["spend"] <= roster.share_cap(r["budget"]) * r["budget"] for x in r["lines"])
        assert r["floor"] <= r["mid"] <= r["high"]
        assert (max(x["posts"] for x in r["lines"]) > 1) <= (r["budget"] >= roster.WAVES_FROM)
        sizes.append(len(r["lines"]))
    assert sizes == sorted(sizes) and sizes[0] <= 3 and sizes[-1] >= 40


def test_hardly_any_choice_takes_the_steadiest_and_says_so():
    k = data()[2]
    c = [dict(id=str(i), usual=10_000., mid=0., sigma=s, price=5000., fit=.9, age="good") for i, s in enumerate((1.4, .5, .9))]
    r = roster.plan(c, 10_000, k, sims=200)
    assert {x["id"] for x in r["lines"]} == {"1", "2"} and "lower diversification" in r["notes"][0]


def test_leftover_money_is_explained():
    r = ask("Pet food, ₹10 lakh")
    assert r["left"] > 0 and "stays unspent" in r["said"] and {x["top"][0][0] for x in r["lines"]} == {"pets"}


def test_adults_only_keeps_out_young_audiences_and_asks_for_proof():
    r, w = ask("Craft whisky, ₹15 lakh"), data()[0][WEEK]
    for x in r["lines"]:
        assert w["age"][x["row"]] not in "KT" and not w["teen"][x["row"]] and x["proof"]


def test_forecasts_are_never_changed():
    w = data()[0][WEEK]
    for x in ask("A dating app, ₹10,00,000")["lines"]:
        assert (x["mid"], x["sigma"], x["usual"]) == (w["mid"][x["row"]], w["sigma"][x["row"]], w["usual"][x["row"]])


def test_pool_is_large_and_anonymous():
    raw = json.loads((DATA / "pool.json").read_text())
    who = {i for w in raw for i in w["id"]}
    assert 2000 <= len(who) <= 5000 and all(re.fullmatch(r"C\d{4}", i) for i in who)
    assert set(raw[0]) == {"day", "scout", "id", "usual", "mid", "sigma", "subs", "age", "teen", "flag", "india", "jump", "real"}
    assert all(float(f"{u:.2g}") == u for w in raw for c in ("usual", "subs") for u in w[c])
    z = np.load(DATA / "topics.npz")
    assert len(z["prof"]) == sum(len(w["id"]) for w in raw) and not {"pewdiepie", "shane", "ksi", "morgz", "halsey", "aaron", "kendall", "drake", "trump", "brooks", "reina", "scrooge", "apple"} & set(z["words"].tolist())
