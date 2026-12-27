import numpy as np
import pandas as pd
from pipeline.features import FEATURES
from pipeline.model import Model


def fake(n, seed):
    r = np.random.default_rng(seed)
    d = pd.DataFrame(r.normal(size=(n, len(FEATURES))), columns=FEATURES)
    d["paid"] = (r.random(n) < .4).astype(float)
    d["cat"] = r.integers(0, 3, n).astype(float)
    d["ch"] = r.integers(0, n // 10, n).astype(str)
    d["y"] = .8 * d.last5 - .3 * d.paid + r.normal(0, .6, n)
    return d


def test_ranges_are_ordered_and_honest_and_signal_is_found():
    m = Model(max_iter=80, min_samples_leaf=30).fit(fake(8000, 1), fake(6000, 2))
    t = fake(6000, 3)
    p = m.predict(t)
    assert (p.lo <= p.mid).all() and (p.mid <= p.hi).all()
    ads = t.paid > 0
    assert abs(((t.y >= p.lo) & (t.y <= p.hi))[ads].mean() - .8) < .03
    assert (t.y - p.mid).abs().mean() < .8 * t.y.abs().mean()


def test_big_creators_in_one_category_are_corrected_and_others_are_not():
    def biased(n, seed):
        d = fake(n, seed)
        d.loc[(d["cat"] == 1) & (d.base > 1.28) , "y"] -= .6
        return d
    m = Model(max_iter=5, min_samples_leaf=2000).fit(biased(8000, 1), biased(20000, 2))
    assert m.shift_[(1.0, True)] < -.3 and abs(m.shift_[(0.0, True)]) < .15
