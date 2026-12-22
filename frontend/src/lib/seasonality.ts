/**
 * How a year's sales spread over its months. The shapes below are illustrative
 * presets suggested while designing the tool, not measurements: they only put
 * the weights near where the usual peaks are, and the user is expected to
 * replace them with the sales of the previous year of the business or a
 * comparable one. Only the ratios between months matter.
 */

export const MONTH_NAMES = [
  "enero", "febrero", "marzo", "abril", "mayo", "junio",
  "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
] as const;

export const FLAT_SEASON: number[] = Array<number>(12).fill(1);

export interface SeasonPreset {
  id: string;
  label: string;
  note: string;
  weights: number[];
}

export const SEASON_PRESETS: SeasonPreset[] = [
  { id: "flat", label: "Sin estacionalidad", note: "Todos los meses pesan lo mismo.", weights: FLAT_SEASON },
  {
    id: "food",
    label: "Alimentos y consumo diario",
    note: "Casi parejo, con un repunte en diciembre.",
    weights: [1, 0.95, 1, 1, 1, 1, 1, 1, 1, 1, 1.05, 1.25],
  },
  {
    id: "appliances",
    label: "Electrodomésticos y tecnología",
    note: "Fuerte en noviembre y, sobre todo, en diciembre.",
    weights: [0.8, 0.8, 0.8, 0.8, 0.9, 0.9, 0.9, 0.9, 0.8, 0.9, 1.4, 2],
  },
  {
    id: "apparel",
    label: "Vestuario",
    note: "Picos en junio y diciembre.",
    weights: [0.8, 0.7, 0.8, 0.8, 1, 1.4, 1, 0.8, 0.8, 0.9, 1.2, 1.8],
  },
  {
    id: "cars",
    label: "Autos",
    note: "Alto en enero por las promociones de inicio de año.",
    weights: [1.5, 1, 1.1, 1, 1, 1, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9],
  },
];

/** Twelve finite weights from 0 to 1,000,000 with at least one above zero: what the engine accepts. */
export const usableSeason = (value: unknown): value is number[] =>
  Array.isArray(value) &&
  value.length === 12 &&
  value.every((w) => typeof w === "number" && Number.isFinite(w) && w >= 0 && w <= 1_000_000) &&
  value.some((w) => w > 0);

export const isFlat = (weights: number[]): boolean => weights.every((w) => w === weights[0]);

/** The preset whose weights the user has not touched, if any. */
export const presetOf = (weights: number[]): SeasonPreset | undefined =>
  SEASON_PRESETS.find((p) => p.weights.length === weights.length && p.weights.every((w, i) => w === weights[i]));
