/**
 * The nine blocks of the Business Model Canvas, the wizard step that asks
 * for each one, and how far the user has filled it: the words written in
 * the canvas and whether the block's figures of the plan are stated.
 *
 * Block names adapted from the Business Model Canvas, Business Model
 * Foundry AG (Strategyzer), CC BY-SA 3.0 (see THIRD_PARTY.md).
 */

import { RELATIONSHIP_LABELS, type BusinessModel } from "./wizardStore";

export type BlockId =
  | "partners"
  | "activities"
  | "resources"
  | "value"
  | "relationships"
  | "channels"
  | "segments"
  | "costs"
  | "revenue";

export const BLOCK_TITLES: Record<BlockId, string> = {
  partners: "Socios clave",
  activities: "Actividades clave",
  resources: "Recursos clave",
  value: "Propuesta de valor",
  relationships: "Relación con clientes",
  channels: "Canales",
  segments: "Segmentos de clientes",
  costs: "Estructura de costos",
  revenue: "Fuentes de ingreso",
};

/** Wizard step (App.tsx, STEP_PATH) where each block is answered. */
export const BLOCK_STEP: Record<BlockId, number> = {
  segments: 2,
  value: 3,
  channels: 4,
  relationships: 5,
  revenue: 6,
  resources: 7,
  activities: 7,
  partners: 7,
  costs: 8,
};

/** Place of each block in the canvas grid: 10 columns, 3 rows (column start, span, row start, span). */
export const BLOCK_GRID: Record<BlockId, [number, number, number, number]> = {
  partners: [1, 2, 1, 2],
  activities: [3, 2, 1, 1],
  resources: [3, 2, 2, 1],
  value: [5, 2, 1, 2],
  relationships: [7, 2, 1, 1],
  channels: [7, 2, 2, 1],
  segments: [9, 2, 1, 2],
  costs: [1, 5, 3, 1],
  revenue: [6, 5, 3, 1],
};

export interface BlockFill {
  /** Entries written in the canvas for this block. */
  words: string[];
  /** The plan's figures of this block are stated (a figure left at 0 counts as not stated). */
  figures: boolean;
}

const clean = (items: (string | undefined)[]) => items.map((s) => (s ?? "").trim()).filter(Boolean);

/** What the canvas holds for each block; `live` replaces a block's words while its step is being typed. */
export function blockFill(model: BusinessModel, live: Partial<Record<BlockId, string[]>> = {}): Record<BlockId, BlockFill> {
  const p = model.plan;
  const words = (block: BlockId, saved: (string | undefined)[]) => clean(live[block] ?? saved);
  return {
    segments: { words: words("segments", model.customer_segments.map((s) => s.name)), figures: p.segment_size > 0 },
    value: { words: words("value", model.value_propositions.map((v) => v.headline || v.description)), figures: p.price > 0 },
    channels: {
      words: words("channels", model.channels.map((c) => c.name)),
      figures: p.distribution_cost_pct > 0 || p.marketing_monthly > 0,
    },
    relationships: {
      words: words("relationships", [
        ...new Set(model.customer_segments.flatMap((s) => (s.relationships ?? []).map((r) => RELATIONSHIP_LABELS[r] ?? r))),
      ]),
      figures: p.credit_sales_pct > 0,
    },
    revenue: { words: words("revenue", model.revenue_streams.map((r) => r.name)), figures: p.penetration_max_pct > 0 },
    resources: {
      words: words("resources", model.key_resources.map((r) => r.name)),
      figures: p.assets.some((a) => a.quantity > 0 && a.unit_cost > 0) || p.staff.some((r) => r.headcount > 0 && r.monthly_salary > 0),
    },
    activities: {
      words: words("activities", model.key_activities.map((k) => k.name)),
      figures: p.capacity_units_per_year > 0 || p.admin_monthly > 0,
    },
    partners: { words: words("partners", model.key_partners.map((k) => k.name)), figures: p.credit_purchases_pct > 0 },
    costs: { words: [], figures: p.required_return_pct > 0 },
  };
}
