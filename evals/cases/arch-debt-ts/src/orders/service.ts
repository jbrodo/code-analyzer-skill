import { Order } from "./model";
import { charge } from "../payments/gateway";
import { reserve } from "../inventory/stock";
import { query } from "../db/client";
import { toCents } from "../shared/money";

export async function placeOrder(customerId: string, sku: string, amount: string): Promise<Order> {
  await reserve(sku, 1);
  const order: Order = { id: crypto.randomUUID(), customerId, total: toCents(amount), status: "new" };
  await query("insert into orders (id, customer_id, total, status) values ($1, $2, $3, $4)",
    [order.id, order.customerId, order.total, order.status]);
  await charge(order.id, order.total);
  return { ...order, status: "paid" };
}
