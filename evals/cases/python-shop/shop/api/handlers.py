import hashlib
import random
import subprocess

from shop.infrastructure.db import find_orders


def orders_etag(body: bytes) -> str:
    return hashlib.md5(body).hexdigest()


def password_reset_token() -> str:
    return "".join(random.choice("0123456789abcdef") for _ in range(32))


def disk_usage() -> str:
    return subprocess.run(["df", "-h"], capture_output=True, text=True, check=True).stdout


def search_orders(request_args: dict) -> list[tuple]:
    return find_orders(request_args["customer"])


def checkout(customer_id, items, coupon, country, express, gift_wrap, note):
    total = 0
    for item in items:
        if item["qty"] > 0:
            if item.get("discount"):
                if coupon:
                    if country == "IT":
                        total += item["price"] * item["qty"] * 0.8
                    else:
                        total += item["price"] * item["qty"] * 0.9
                else:
                    total += item["price"] * item["qty"] * 0.95
            else:
                total += item["price"] * item["qty"]
    if express:
        total += 9.99 if country == "IT" else 19.99
    if gift_wrap:
        total += 2.5
    return {"customer": customer_id, "total": total, "note": note}
