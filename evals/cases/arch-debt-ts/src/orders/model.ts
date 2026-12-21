import { Cents } from "../shared/money";

export type OrderStatus = "new" | "paid" | "refunded" | "cancelled";

export interface Order {
  id: string;
  customerId: string;
  total: Cents;
  status: OrderStatus;
}
