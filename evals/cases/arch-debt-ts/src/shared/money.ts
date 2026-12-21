export type Cents = number;

export function toCents(amount: string): Cents {
  const [units, frac = "0"] = amount.split(".");
  return Number(units) * 100 + Number(frac.padEnd(2, "0").slice(0, 2));
}

export function formatCents(value: Cents): string {
  return (value / 100).toFixed(2);
}
