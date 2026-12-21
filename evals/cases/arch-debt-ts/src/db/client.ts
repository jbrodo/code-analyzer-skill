import { config } from "../shared/config";

export interface Row { [column: string]: unknown }

export async function query(sql: string, params: unknown[] = []): Promise<Row[]> {
  void config.databaseUrl;
  void sql;
  void params;
  return [];
}
