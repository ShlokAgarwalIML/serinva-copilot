import numpy as np
import pandas as pd
import pytest
from pipeline.features import FEATURES, creator_rows, kind, split


def data():
    r = np.random.default_rng(0)
    day = np.arange(17000, 17000 + 60 * 5, 5)
    wk = np.arange(16800, 17300, 7)
    return dict(day=day, views=np.exp(r.normal(9, 1, 60)), paid=r.random(60) < .2, cat=np.zeros(60),
                kinds=r.integers(0, 3, 60), weekly=(wk, np.linspace(1e4, 2e4, len(wk)), np.linspace(1e6, 3e6, len(wk))))


@pytest.mark.parametrize("ahead", [14, 28, 41])
def test_nothing_after_the_planning_day_is_used(ahead):
    a, b, i = data(), data(), 40
    cut = a["day"][i] - ahead
    later = b["day"] > cut
    b["views"][later] *= 50
    b["paid"][later & (np.arange(60) != i)] = True
    wk, s, v = b["weekly"]
    b["weekly"] = (wk, np.where(wk > cut, s * 9, s), np.where(wk > cut, v * 9, v))
    row = lambda d: creator_rows(**d, asks=[(i, cut)])[0][2]
    np.testing.assert_array_equal(row(a), row(b))
    assert len(row(a)) == len(FEATURES)


def test_past_does_matter():
    a, b = data(), data()
    b["views"][:20] *= 3
    assert creator_rows(**a)[5][2] != creator_rows(**b)[5][2]


def test_locked_creators_never_leak():
    day = [17000, 17800, 18000]
    d = pd.DataFrame({"ch": ["a"] * 3 + ["b"] * 3, "day": day * 2, "cut": [x - 14 for x in day] * 2, "locked": [True] * 3 + [False] * 3})
    s = split(d)
    assert set(s["locked"].ch) == {"a"}
    assert all("a" not in set(s[k].ch) for k in ("train", "tune", "test"))


def test_kind():
    assert [kind(t) for t in ("How to contour", "Huge haul", "my life lately", "random")] == [0, 1, 2, 5]
