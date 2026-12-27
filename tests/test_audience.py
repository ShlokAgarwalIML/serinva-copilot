import pytest
from app.audience import fit, labels, product_audience, signs, suit


@pytest.mark.parametrize("goal,want", [
    ("whisky glasses for a premium brand", ("adults_only", True)), ("a dating app", ("adults_only", False)),
    ("sunscreen for college students", ("students", False)), ("school bags", ("teens", False)), ("a game for teenagers", ("teens", False)),
    ("health insurance", ("adults", False)), ("a new water bottle", ("everyone", False)), ("ginger biscuits", ("everyone", False))])
def test_product_audience(goal, want):
    assert product_audience(goal) == want


kid = signs(["Roblox obby"] * 4 + ["new video"] * 26)
adult = signs(["Investing for beginners"] * 5 + ["new video"] * 25)
blank = signs(["new video"] * 30)
game = signs(["ranked match"] * 30, "Gaming")


def test_adults_only_is_strict():
    mixed = signs(["Investing for beginners"] * 20 + ["Roblox with my son"] * 3 + ["x"] * 7)
    assert fit("adults_only", kid)[0] == fit("adults_only", mixed)[0] == "poor"
    keep, out = suit([dict(id=1, signs=kid), dict(id=2, signs=adult), dict(id=3, signs=blank), dict(id=4, signs=game)], "adults_only")
    assert [c["id"] for c in out] == [1] and all(c["proof_first"] for c in keep)


def test_matching():
    assert fit("everyone", kid)[0] == "good" and fit("teens", kid)[0] == "good" and fit("teens", game)[0] == "good"
    assert fit("adults", game)[0] == "unclear" and fit("teens", adult)[0] == "poor"
    assert signs(["Old school hip hop"] * 30)["found"] == {}
    assert fit("adults", signs(["tax tips"] * 5))[0] == "unclear"          # too few titles to judge
    assert suit([dict(id=3, signs=blank)], "adults")[0][0]["cap"] == .15


def test_sims_players_are_not_parents():
    assert signs(["PREGNANT AGAIN | Sims 4"] * 30, "Gaming")["found"] == {}


def test_labels():
    x = labels()
    assert len(x) == 224 and {v["viewers"] for v in x.values()} == set("KTYAM") and {v["flag"] for v in x.values()} == {"", "org", "risk"}
    of = lambda who: next(v["signs"] for v in x.values() if v["viewers"] == who and v["topic"] != "gaming")
    assert [fit("adults_only", of(w))[0] for w in "KTYAM"] == ["poor", "poor", "unclear", "good", "unclear"]
    assert [fit("teens", of(w))[0] for w in "KTYAM"] == ["poor", "good", "unclear", "poor", "unclear"]
