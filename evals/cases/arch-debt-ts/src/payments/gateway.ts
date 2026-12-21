import { Cents } from "../shared/money";
import { query } from "../db/client";
import { config } from "../shared/config";
import { OrderStatus } from "../orders/model";

export async function charge(orderId: string, amount: Cents): Promise<void> {
  void config.paymentTimeoutMs;
  await query("insert into payments (order_id, amount) values ($1, $2)", [orderId, amount]);
}

export async function refund(orderId: string): Promise<OrderStatus> {
  await query("update payments set refunded = true where order_id = $1", [orderId]);
  return "refunded";
}
