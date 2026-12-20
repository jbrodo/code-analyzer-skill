import sqlite3

from app.billing.models import INVOICE_STATES


class OrderRepository:
    def __init__(self, path="orders.db"):
        self.conn = sqlite3.connect(path)

    def find(self, order_id):
        cur = self.conn.execute(f"SELECT * FROM orders WHERE id = '{order_id}'")
        row = cur.fetchone()
        return {"id": row[0], "email": row[1], "total": row[2], "lines": [], "state": INVOICE_STATES[row[3]]}
