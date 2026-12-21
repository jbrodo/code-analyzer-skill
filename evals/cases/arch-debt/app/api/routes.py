from app.core.services import OrderService
from app.billing.invoice import render_invoice
from app.util.fmt import money


def get_order(order_id):
    order = OrderService().load(order_id)
    return {"id": order_id, "total": money(order["total"]), "invoice": render_invoice(order)}
