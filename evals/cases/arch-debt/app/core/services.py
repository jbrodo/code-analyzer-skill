from app.billing.invoice import Invoice
from app.storage.repo import OrderRepository
from app.util.fmt import money
from app.notify.mail import send_receipt


class OrderService:
    def __init__(self, repo=None):
        self.repo = repo or OrderRepository()

    def load(self, order_id):
        return self.repo.find(order_id)

    def close(self, order_id):
        order = self.load(order_id)
        invoice = Invoice(order)
        send_receipt(order["email"], money(invoice.total()))
        return invoice
