from dataclasses import dataclass

from shop.infrastructure.db import save_order


@dataclass
class Order:
    id: int
    customer_id: int
    total_cents: int

    def place(self) -> None:
        save_order(self)
