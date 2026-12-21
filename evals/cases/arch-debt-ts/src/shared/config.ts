export const config = {
  databaseUrl: process.env.DATABASE_URL ?? "postgres://localhost/shop",
  paymentTimeoutMs: Number(process.env.PAYMENT_TIMEOUT_MS ?? 5000),
};
