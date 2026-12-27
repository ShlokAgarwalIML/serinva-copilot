import numpy as np
import pytest
from app.goal import intent
from pipeline.talk_v1 import answer, make, question, read_goal, tell, turn, worded

NOISE = (np.array([-1., 0, 1]), np.array([.2, .6, .2]))
SIGN = {"young": {"young": 1.}, "adult": {"adults": 1.}, "student": {"students": 1.}}


def c(i, topic="beauty", who="student", price=1e5, usual=1e5, flag=""):
    return dict(id=f"C{i:03d}", usual=usual, mid=0., mean=0., width=.5, price=price, topic=topic, flag=flag, signs={"n": 50, "found": SIGN[who], "gaming": False})


POOL = [c(1, usual=9e5), c(2), c(3, who="adult"), c(4, who="young"), c(5, "sports"), c(6, flag="org"), c(7, "food", "young"), c(8, "food", "adult")]


def test_goal_and_question():
    s = read_goal("Launch sunscreen to college students with ₹10,00,000")
    assert (s["group"], s["budget"]) == ("students", 1e6) and question(s, POOL, NOISE) is None
    assert question(read_goal("Launch sunscreen"), POOL, NOISE)[0] == "budget"
    s = answer(read_goal("Launch sunscreen"), "budget", "8 lakh")
    assert s["budget"] == 8e5
    assert question(answer(s, "group", "everyone"), POOL, NOISE) is None      # one audience question at most
    assert question(read_goal("10 lakh for our tea"), POOL, NOISE) is None     # suits everyone, so no question
    assert read_goal("rum brand, twenty lakh")["budget"] == 2e6


def test_young_viewers_never_get_whisky():
    p = make(read_goal("₹10,00,000 for a whisky brand"), POOL, NOISE)
    assert p.ids == {"C008"}


@pytest.mark.parametrize("t,want", [("Why not C002?", "why_not"), ("drop C001", "drop"), ("Cut the budget to ₹6,00,000", "budget"), ("don't approve yet", "unknown"),
                                    ("approve", "approve"), ("not approved", "unknown"), ("C001 instead of C002", "unknown"), ("what does C001 bring", "why")])
def test_intent(t, want):
    assert intent(t)[0] == want


def test_turns():
    s = read_goal("Launch sunscreen to college students with ₹3,00,000")
    p = make(s, POOL, NOISE)
    assert "newsroom" in turn(s, "add C006", POOL, p, NOISE)[2] and "sports" in turn(s, "why not C005?", POOL, p, NOISE)[2]
    s2, p2, _ = turn(s, "drop C001", POOL, p, NOISE)
    assert "C001" not in p2.ids and "C001" in turn(s2, "please keep C001", POOL, p2, NOISE)[1].ids
    assert turn(s, "budget is 5 thousand", POOL, p, NOISE)[1] is p             # an impossible change keeps the last plan


def test_model_wording_cannot_add_figures():
    plain = tell(read_goal("sunscreen for students ₹3,00,000"), make(read_goal("sunscreen for students ₹3,00,000"), POOL, NOISE), POOL)
    assert worded(plain, plain + " That doubles sales by 40%.") == plain == worded(plain, plain + " C999 is better.")
    assert worded(plain, "Good news. " + plain) != plain
