import numpy as np
import pytest
from app.planner import ask_needed, expected, moved, plan, why_not

R = np.random.default_rng(4)
NOISE = (R.normal(0, .7, 500), np.full(500, 1 / 500))


def cands(n=40):
    r = np.random.default_rng(1)
    return [dict(id=f"c{i}", usual=float(np.exp(r.normal(10.5, 1))), mid=float(m := r.normal(0, .3)), mean=float(m + .3),
                 price=float(r.uniform(2e4, 3e5)), width=1., trend=0., cap=1., haircut=0.) for i in range(n)]


@pytest.mark.parametrize("b", [1_000_000, 600_000, 70_000])
def test_never_over_budget_and_floor_is_lowest(b):
    p = plan(cands(), b, NOISE)
    assert p.lines and p.spent <= b and 0 < p.floor < p.mid < p.high


def test_changed_prediction_changes_plan():
    c = cands()
    a = plan(c, 1e6, NOISE)
    next(x for x in c if x["id"] == a.lines[0]["id"]).update(mean=-9, mid=-9)
    assert plan(c, 1e6, NOISE).ids != a.ids


def test_trend_lifts_middle_never_floor():
    c = cands(6)
    a = plan(c, 1e9, NOISE)
    for x in c:
        x["trend"] = .4
    b = plan(c, 1e9, NOISE)
    assert a.ids == b.ids and b.mid > a.mid and b.floor == a.floor


def test_audit_can_only_lower():
    c = cands(1)[0]
    assert expected(c | {"haircut": .5}) < expected(c) == expected(c | {"haircut": -5})
    assert plan([c | {"haircut": .5}], 1e9, NOISE).floor < plan([c], 1e9, NOISE).floor
    assert plan([c | {"cap": .01}], 1e6, NOISE).note == "budget_too_small"


def test_edges():
    c = cands()
    assert plan(c, 100, NOISE).note == "budget_too_small"
    assert plan([], 1e6, NOISE).note == "no_candidates"
    p = plan(c, 1e6, NOISE)
    assert why_not(c, 1e6, NOISE, p.lines[0]["id"], p)[0] == "already_in"
    assert why_not(c, 1e6, NOISE, "nobody", p)[0] == "unknown"
    out = next(x["id"] for x in c if x["id"] not in p.ids)
    s, q = why_not(c, 1e6, NOISE, out, p)
    assert s == "compared" and out in q.ids and q.spent <= 1e6
    assert plan(c, 1e4, NOISE, include=["c0"]).note == "must_haves_cost_more_than_budget"


def test_question_only_when_money_moves():
    c = cands()
    a = plan(c, 1e6, NOISE)
    assert moved(a, a) == 0 and not ask_needed([a, a])
    assert ask_needed([a, plan(c, 1e6, NOISE, exclude=a.ids)])


def test_steadier_creators_give_a_higher_floor():
    c = cands(3)
    assert plan([x | {"width": .5} for x in c], 1e9, NOISE).floor > plan(c, 1e9, NOISE).floor


def test_later_money_leans_but_never_abandons():
    from app.planner import lean
    w = lean(np.array([.5, 1, 2]))
    assert abs(w.sum() - 1) < 1e-9 and w[0] < w[1] < w[2] and w[0] > .15
    assert (lean(np.zeros(4)) == .25).all()

