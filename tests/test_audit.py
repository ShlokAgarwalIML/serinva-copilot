import numpy as np
from pipeline.audit import audit

wk = np.arange(17000, 17000 + 7 * 40, 7)


def series(jump_s=0, jump_v=0, at=30):
    s, v = np.full(40, 100.), np.full(40, 10_000.)
    s[at] += jump_s
    v[at] += jump_v
    return wk, 20_000 + s.cumsum(), 1e6 + v.cumsum()


def test_audit():
    end = wk[-1]
    assert not audit(series(), end)["flag"]
    r = audit(series(jump_s=5000), end)
    assert r["flag"] and r["week"] == wk[30]
    assert not audit(series(jump_s=5000, jump_v=90_000), end)["flag"]      # a real hit brings views too
    assert not audit(series(jump_s=5000), wk[29])["flag"]                  # not visible before it happened
    assert audit(None, end)["reason"] == "no_history"
