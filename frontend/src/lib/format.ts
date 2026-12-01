/**
 * Numbers in the Spanish style (1.234.567,8), grouping thousands also for
 * four-digit numbers: the "es" locale leaves 4800 ungrouped next to 16.848.
 */
export function formatNumber(value: number, digits = 1): string {
  if (!Number.isFinite(value)) return "—";
  const text = value
    .toLocaleString("en-US", { maximumFractionDigits: digits })
    .replace(/[,.]/g, (c) => (c === "," ? "." : ","));
  return /^-0(,0*)?$/.test(text) ? "0" : text;
}

export const money = (value: number): string => formatNumber(Math.round(value), 0);

/** Decimal points of labels the engine writes in English ("0.50%") as decimal commas. */
export const decimalComma = (label: string): string => label.replace(/(\d)\.(\d)/g, "$1,$2");
