import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

S = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(S))


def load(name):
    spec = importlib.util.spec_from_file_location(name, S / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_llm_baseline_offline():
    t = load("test2_llm_baseline")
    ok = json.dumps({"forecasts": [{"id": i, "low": .5, "mid": 1, "high": 2} for i in (3, 4)]})
    assert t.parse(ok, [3, 4]) == {3: [.5, 1, 2], 4: [.5, 1, 2]}
    for bad in (ok.replace('"low": 0.5', '"low": 3'), ok.replace('"low": 0.5', '"low": 0')):
        with pytest.raises(ValueError):
            t.parse(bad, [3, 4])
    with pytest.raises(ValueError):
        t.parse(ok, [3, 4, 5])
    reply = {"steps": [{"type": "user_input", "content": [{"type": "text", "text": "q"}]}, {"type": "thought", "summary": [{"type": "text", "text": "hm"}]},
                       {"type": "model_output", "content": [{"type": "text", "text": ok}]}]}
    assert t.texts(reply) == [ok]
    assert t.ask(["x"] * 5, [3, 4], lambda _: ok) == t.parse(ok, [3, 4])
    y = np.random.default_rng(0).normal(0, .5, 400)
    a = pd.DataFrame({"y": y, "lo": y - .3, "mid": y + .1, "hi": y + .3})
    r = t.score(a, {i: [.5, 1, 2] for i in range(400)})
    assert r["verdict on average error"] == r["verdict on range score"] == "we win" and r["our frozen model"]["80% range held"] == 1


@pytest.mark.parametrize("why, calls_made, saved", [
    ("limit: 20 requests per day", 2, 2), ("quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier", 2, 2), ("requests per minute, limit: 0, retry in 30s", 2, 2),
    ("something unclear", 2, 2), ("GenerateRequestsPerMinutePerProjectPerModel, limit: 5", 4, 6), ("not json", 2, 2)])
def test_llm_baseline_wastes_no_calls(tmp_path, monkeypatch, why, calls_made, saved):
    import io
    import urllib.error
    t, calls, naps = load("test2_llm_baseline"), [], []

    def call(text, _):
        ids = [int(x.split(".")[0]) for x in text.splitlines() if x[:1].isdigit()]
        calls.append(ids)
        if len(calls) == 2:
            if why == "not json":
                return why
            raise urllib.error.HTTPError("u", 429, "", {}, io.BytesIO(why.encode()))
        return json.dumps({"forecasts": [{"id": i, "low": .5, "mid": 1, "high": 2} for i in ids]})

    for k, v in {"RAW": tmp_path / "raw", "BAD": tmp_path / "bad", "BATCH": 2, "call": call, "key": lambda: "x"}.items():
        monkeypatch.setattr(t, k, v)
    monkeypatch.setattr(t.time, "sleep", naps.append)
    if saved < 6:
        with pytest.raises(SystemExit, match=f"{saved} of 6"):
            t.run(["a"] * 6)
        assert naps == [15] and calls == [[0, 1], [2, 3]]
        assert sorted(t.run(["a"] * 6)) == list(range(6)) and calls[2:] == [[2, 3], [4, 5]]      # picks up where it stopped, asks nothing twice
    else:
        assert sorted(t.run(["a"] * 6)) == list(range(6)) and naps == [15, 65, 15] and len(calls) == calls_made


def test_llm_baseline_ignores_a_key_left_in_the_shell(tmp_path, monkeypatch):
    t = load("test2_llm_baseline")
    (tmp_path / ".env").write_text("GEMINI_API_KEY='fresh'\n")
    monkeypatch.setattr(t, "ROOT", tmp_path)
    monkeypatch.setenv("GEMINI_API_KEY", "stale")
    assert t.key() == "fresh"


def test_repeat_test_spots_a_change_but_not_rounding(tmp_path):
    r = load("repeat_test")
    a = {"x": {"y": [.5, .25]}, "ok": True}
    assert r.gaps(a, {"x": {"y": [.5 + 1e-9, .25]}, "ok": True}) == []
    assert r.gaps(a, {"x": {"y": [.5, .26]}, "ok": True}) == [("x > y[1]", .25, .26)]
    assert len(r.gaps(a, {"x": {"y": [.5]}})) == 2                               # a missing number and a missing key both count
    assert r.fingerprints()[0] == []                                             # the published code is still the frozen code
