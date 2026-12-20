import sqlite3
import requests


def add_tag(tag, tags=[]):
    tags.append(tag)
    return tags


def find_orders(conn: sqlite3.Connection, customer: str):
    cur = conn.cursor()
    cur.execute(f"SELECT id, total FROM orders WHERE customer = '{customer}'")
    return cur.fetchall()


def total_with_vat(amount: float) -> float:
    return round(amount * 1.22, 2)


def notify(url: str, payload: dict) -> bool:
    try:
        requests.post(url, json=payload)
        return True
    except:
        return True
