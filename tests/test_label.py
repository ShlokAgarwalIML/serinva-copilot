import pytest
from pipeline.label import is_paid


@pytest.mark.parametrize("text,want", [
    ("Sponsored by Acme", True), ("Thanks to Acme for sponsoring!", True), ("new look #ad", True),
    ("This video is not sponsored", False), ("This isn't sponsored by anyone", False),
    ("no paid promotion here", False), ("#adventure time", False), ("", False), (None, False)])
def test_is_paid(text, want):
    assert is_paid(text) is want
