from app.core.services import OrderService


def force_close(order_id):
    return OrderService().close(order_id)
