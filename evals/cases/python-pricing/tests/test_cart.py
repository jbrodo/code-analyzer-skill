from decimal import Decimal

from pricing.cart import total


def test_total_italy_without_coupon():
    assert total([(Decimal("10.00"), 2)], "IT") == Decimal("24.40")


def test_total_with_percentage_coupon():
    assert total([(Decimal("100.00"), 1)], "US", "PCT10") == Decimal("90.00")


def test_total_germany():
    assert total([(Decimal("10.00"), 1)], "DE")
