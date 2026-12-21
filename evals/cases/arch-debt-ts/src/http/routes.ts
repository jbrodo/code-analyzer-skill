import { placeOrder } from "../orders/service";
import { refund } from "../payments/gateway";
import { currentUser } from "../auth/session";
import { dailySales } from "../reports/sales";

export async function handle(path: string, token: string, body: Record<string, string>): Promise<unknown> {
  const user = await currentUser(token);
  if (!user) return { status: 401 };
  if (path === "/orders") return placeOrder(user, body.sku, body.amount);
  if (path === "/refunds") return refund(body.orderId);
  if (path === "/reports/daily") return dailySales(body.day);
  return { status: 404 };
}
