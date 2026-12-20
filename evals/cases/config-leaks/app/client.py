import requests

from app import settings


def fetch_invoices(customer_id: str) -> list[dict]:
    resp = requests.get(
        f"https://partner.example.net/invoices/{customer_id}",
        headers={"Authorization": f"Bearer {settings.PAYMENT_API_TOKEN}"},
        verify=False,
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()
