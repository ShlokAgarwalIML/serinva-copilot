import pytest
from app.language import check_numbers, read_budget, rupees


@pytest.mark.parametrize("text,want", [
    ("sunscreen for college students, we have ₹10 lakh", 1e6), ("budget ₹10,00,000", 1e6), ("Rs. 50k for 18-24 year olds", 5e4),
    ("about 1M", 1e6), ("10L please", 1e6), ("1.5 crore", 1.5e7), ("Cut the budget to ₹6,00,000", 6e5),
    ("cut it from 10 lakh to 6 lakh", 6e5), ("reach 2 million people with 5 lakh", 5e5), ("we have 600000", 6e5),
    ("$10,000", None), ("sunscreen for college students", None), ("either 5 lakh or 9 lakh", None), ("", None), ("₹0", None)])
def test_budget(text, want):
    assert read_budget(text) == want


def test_rupees():
    assert [rupees(x) for x in (0, 999, 60000, 1e6, 12345678)] == ["₹0", "₹999", "₹60,000", "₹10,00,000", "₹1,23,45,678"]


@pytest.mark.parametrize("text,ok", [
    ("Spend ₹1,40,000 across 7 creators.", True), ("Spend 1.4 lakh across seven creators.", True),
    ("Expect 20% more.", False), ("You could double your reach.", False), ("Five creators fit.", False), ("No figures here.", True)])
def test_invented_figures_are_caught(text, ok):
    assert check_numbers(text, [140000, 7]) is ok
