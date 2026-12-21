import { query } from "../db/client";

export async function reserve(sku: string, quantity: number): Promise<void> {
  await query("update stock set reserved = reserved + $2 where sku = $1", [sku, quantity]);
}
