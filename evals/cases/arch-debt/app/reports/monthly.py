from app.core.services import OrderService


def monthly(ids):
    service = OrderService()
    return [service.load(i) for i in ids]
