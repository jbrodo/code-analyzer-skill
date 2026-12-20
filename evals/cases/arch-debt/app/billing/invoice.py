from app.core.services import OrderService
from app.util.fmt import money


class Invoice:
    def __init__(self, order):
        self.order = order

    def total(self):
        return sum(line["price"] * line["qty"] for line in self.order["lines"])


def render_invoice(order):
    return f"Invoice {order['id']}: {money(Invoice(order).total())}"


def reissue(order_id):
    return OrderService().close(order_id)
