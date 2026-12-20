"""Shopping cart totals with discounts, coupons and tax."""
from decimal import ROUND_HALF_UP, Decimal

TAX_RATES = {"IT": Decimal("0.22"), "DE": Decimal("0.19"), "US": Decimal("0")}


class CouponError(ValueError):
    pass


def line_total(unit_price: Decimal, quantity: int) -> Decimal:
    if quantity <= 0:
        raise ValueError("quantity must be positive")
    return unit_price * quantity


def apply_coupon(subtotal: Decimal, coupon: str | None) -> Decimal:
    if coupon is None:
        return subtotal
    if coupon.startswith("PCT"):
        pct = int(coupon[3:])
        if not 0 < pct <= 50:
            raise CouponError(f"invalid percentage coupon: {coupon}")
        return subtotal * (100 - pct) / 100
    if coupon.startswith("OFF"):
        amount = Decimal(coupon[3:])
        return max(subtotal - amount, Decimal("0"))
    raise CouponError(f"unknown coupon: {coupon}")


def total(items: list[tuple[Decimal, int]], country: str, coupon: str | None = None) -> Decimal:
    subtotal = sum((line_total(p, q) for p, q in items), Decimal("0"))
    discounted = apply_coupon(subtotal, coupon)
    rate = TAX_RATES.get(country)
    if rate is None:
        raise ValueError(f"no tax rate for {country}")
    gross = discounted * (1 + rate)
    return gross.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
