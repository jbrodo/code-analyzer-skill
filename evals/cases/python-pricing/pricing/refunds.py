"""Refunds: never imported by the tests."""
from decimal import Decimal


def refund_amount(paid: Decimal, returned_ratio: Decimal, restocking_fee: Decimal) -> Decimal:
    if not Decimal("0") <= returned_ratio <= Decimal("1"):
        raise ValueError("returned_ratio must be between 0 and 1")
    amount = paid * returned_ratio - restocking_fee
    return amount if amount > 0 else Decimal("0")
