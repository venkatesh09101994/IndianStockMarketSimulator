const inrFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const numberFormatter = new Intl.NumberFormat('en-IN', {
  maximumFractionDigits: 2,
});

/** Format a rupee amount with Indian digit grouping (₹1,23,456.78). */
export function formatINR(value: number | null | undefined): string {
  const n = Number(value);
  return inrFormatter.format(Number.isFinite(n) ? n : 0);
}

/** Format a number with Indian digit grouping (12,34,567.89). */
export function formatNumberIN(value: number | null | undefined): string {
  const n = Number(value);
  return numberFormatter.format(Number.isFinite(n) ? n : 0);
}
