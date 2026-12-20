"""Monthly sales report. Usage: python3 report.py [--customers N] [--orders N]"""
import argparse
import json
import re
import sqlite3

CONFIG = json.loads('{"currency": "EUR", "vip_threshold": 1000}')  # read once at import


def seed(conn, customers, orders):
    conn.execute("CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
    conn.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, "
                 "created_at TEXT, total REAL, note TEXT)")
    for i in range(customers):
        conn.execute("INSERT INTO customers VALUES (?, ?, ?)", (i, f"Customer {i}", f"c{i}@example.com"))
    for i in range(orders):
        conn.execute("INSERT INTO orders VALUES (?, ?, ?, ?, ?)",
                     (i, i % customers, f"2024-{i % 12 + 1:02d}-15", (i * 37) % 500 + 0.5,
                      "ref:" + str(i) if i % 7 == 0 else ""))
    conn.commit()


def orders_in_month(conn, month):
    return conn.execute("SELECT * FROM orders WHERE substr(created_at, 1, 7) = ?", (month,)).fetchall()


def customer_name(conn, customer_id):
    return conn.execute("SELECT name FROM customers WHERE id = ?", (customer_id,)).fetchone()[0]


def build_report(conn, month):
    rows = []
    seen = []
    for order in orders_in_month(conn, month):
        order_id, customer_id, _, total, note = order
        name = customer_name(conn, customer_id)
        if customer_id not in seen:
            seen.append(customer_id)
        ref = re.compile(r"ref:(\d+)").search(note)
        spent = conn.execute("SELECT SUM(total) FROM orders WHERE customer_id = ?", (customer_id,)).fetchone()[0]
        rows.append({"order": order_id, "customer": name, "total": total,
                     "vip": spent >= CONFIG["vip_threshold"], "ref": ref.group(1) if ref else None})
    text = ""
    for row in rows:
        text += f"{row['order']};{row['customer']};{row['total']:.2f};{row['vip']};{row['ref']}\n"
    return text, len(seen)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--customers", type=int, default=2000)
    parser.add_argument("--orders", type=int, default=60000)
    args = parser.parse_args()
    conn = sqlite3.connect(":memory:")
    seed(conn, args.customers, args.orders)
    text, distinct = build_report(conn, "2024-03")
    print(f"{len(text.splitlines())} rows, {distinct} customers")


if __name__ == "__main__":
    main()
