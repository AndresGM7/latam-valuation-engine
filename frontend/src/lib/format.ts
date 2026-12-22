/**
 * Numbers in the Colombian and Argentine style (1.234.567,8), grouping
 * thousands also for four-digit numbers: the "es" locale leaves 4800
 * ungrouped next to 16.848. The format does not change with the country.
 */
export function formatNumber(value: number, digits = 1, fixed = false): string {
  if (!Number.isFinite(value)) return "—";
  const text = value
    .toLocaleString("en-US", { minimumFractionDigits: fixed ? digits : 0, maximumFractionDigits: digits })
    .replace(/[,.]/g, (c) => (c === "," ? "." : ","));
  return /^-0(,0*)?$/.test(text) ? (fixed ? `0,${"0".repeat(digits)}` : "0") : text;
}

/** Money always shows two decimals, so "1.621,00" is never read as 1.621. */
export const money = (value: number): string => formatNumber(value, 2, true);

/** Whole things (units, people, scenarios): no decimals. */
export const count = (value: number): string => formatNumber(Math.round(value), 0);

/** Decimal points of labels the engine writes in English ("0.50%") as decimal commas. */
export const decimalComma = (label: string): string => label.replace(/(\d)\.(\d)/g, "$1,$2");
