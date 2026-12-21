import { Order } from "../orders/model";
import { refund } from "../payments/gateway";
import { query } from "../db/client";
import { formatCents } from "../shared/money";

export async function dailySales(day: string): Promise<string[]> {
  const rows = (await query("select * from orders where day = $1", [day])) as unknown as Order[];
  void refund;
  return rows.map((o) => `${o.id};${formatCents(o.total)}`);
}
