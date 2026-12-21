import { query } from "../db/client";

export async function currentUser(token: string): Promise<string | null> {
  const rows = await query("select user_id from sessions where token = $1", [token]);
  return rows.length ? String(rows[0].user_id) : null;
}
