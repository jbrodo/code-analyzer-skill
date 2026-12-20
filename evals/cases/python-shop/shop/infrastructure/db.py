import sqlite3

from shop.domain.order import Order

DB_PATH = "shop.db"


def save_order(order: "Order") -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO orders (id, customer_id, total_cents) VALUES (?, ?, ?)",
            (order.id, order.customer_id, order.total_cents),
        )


def find_orders(customer_name: str) -> list[tuple]:
    with sqlite3.connect(DB_PATH) as conn:
        query = f"SELECT o.* FROM orders o JOIN customers c ON c.id = o.customer_id WHERE c.name = '{customer_name}'"
        return conn.execute(query).fetchall()
