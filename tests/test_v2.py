"""Lean v2: it may not read the unmade video, and its locked look happens once, with the frozen code."""
import pytest

pytest.importorskip("lightgbm")
from pipeline.features import FEATURES  # noqa: E402
from v2 import features, final, model, planner  # noqa: E402


def test_never_reads_the_unmade_video():
    assert not set(features.TARGET_ONLY) & set(model.X)
    assert set(features.TARGET_ONLY) < set(FEATURES)
    assert not set(features.AGE) & set(model.X)


def test_locked_look_happens_once(tmp_path, monkeypatch):
    (tmp_path / "results").mkdir()
    (tmp_path / "results/v2_locked.json").write_text("{}")
    monkeypatch.setattr(final, "DATA", tmp_path / "data")
    monkeypatch.setattr(final, "check_frozen", lambda: None)
    with pytest.raises(FileExistsError):
        final.main("locked")


def test_changed_file_stops_the_run(tmp_path, monkeypatch):
    (tmp_path / "results").mkdir()
    (tmp_path / "a.py").write_text("changed")
    (tmp_path / "results/v2_pass_marks.md").write_text("\n".join(f"- a.py {'0' * 64}" for _ in range(14)) + "\n")
    monkeypatch.setattr(final, "DATA", tmp_path / "data")
    with pytest.raises(AssertionError, match="changed after"):
        final.check_frozen()


def test_plan_stays_in_budget_and_in_order():
    c = [dict(id=str(i), price=50_000 + 9_000 * i, usual=20_000 + 5_000 * i, mid=0.1, sigma=0.7) for i in range(30)]
    k = model.PLAN | dict(miss=[-1., 0., 1.], miss_w=[.3, .4, .3], shock=[-.05, .05], shock_w=[.5, .5])
    p = planner.plan(c, 500_000, k)
    assert p["spent"] <= 500_000 and len(p["ids"]) <= 10
    assert p["floor"] <= p["mid"] <= p["high"]
