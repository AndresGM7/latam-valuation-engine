/**
 * The ledger of the results page in Spanish: each parameter's name and its
 * value with the unit the engine writes (src/core/canvas/analysis.py,
 * ledger). Rates come as ratios (0.03 = 3 %). A unit not listed here is
 * shown as the engine writes it.
 */

import type { PlanLedgerEntry } from "../api/client";
import { decimalComma, formatNumber, money } from "./format";

const LABELS: Record<string, string> = {
  expected_inflation: "Inflación de largo plazo",
  corporate_tax_rate: "Impuesto de renta",
  employer_cost_factor: "Factor de costo del empleador",
  minimum_wage_monthly: "Salario mínimo mensual",
  terminal_growth: "Crecimiento después del horizonte",
  tax_loss_carryforward: "Compensación de pérdidas fiscales",
};

const ASSET_CLASSES: Record<string, string> = {
  computers: "computadores",
  furniture: "muebles",
  machinery: "maquinaria",
  vehicles: "vehículos",
  buildings: "construcciones",
};

export function ledgerLabel(name: string): string {
  if (LABELS[name]) return LABELS[name];
  const [group, key] = name.split(".");
  if (group === "expected_inflation_path") return `Inflación esperada ${key}`;
  if (group === "corporate_tax_schedule") return `Impuesto de renta ${key}`;
  if (group === "depreciation_years") return `Vida útil: ${ASSET_CLASSES[key] ?? key}`;
  return name;
}

const QUALIFIERS: Record<string, string> = {
  "December on December": "diciembre contra diciembre",
  average: "promedio",
  "calendar year": "año calendario",
  "next twelve months": "próximos doce meses",
};

const CARRYFORWARD: Record<string, string> = {
  indexed: "indexada",
  "no time limit": "sin límite de tiempo",
};

function carryforward(detail: string): string {
  return detail
    .split(", ")
    .map((part) => {
      if (CARRYFORWARD[part]) return CARRYFORWARD[part];
      const years = part.match(/^(\d+) years$/);
      if (years) return `${years[1]} años`;
      const cap = part.match(/^up to (\d+)% of each year's profit$/);
      if (cap) return `hasta ${cap[1]} % de la utilidad de cada año`;
      return part;
    })
    .join(", ");
}

/** The engine writes its notes in English; the screen shows them in Spanish. */
export function ledgerNote(note: string | null | undefined): string | null {
  if (!note) return null;
  const set = note.match(/^Set in the questionnaire; the country default is (.+)\.$/);
  if (set) return `Definido en el cuestionario; el valor del país es ${decimalComma(set[1])}.`;
  return note;
}

/** The value and its unit as one readable phrase. */
export function ledgerValue(row: PlanLedgerEntry): string {
  const { name, value, unit } = row;
  if (name === "employer_cost_factor") return `${formatNumber(value, 4)} × el salario`;
  const monthly = unit.match(/^([A-Z]{3})\/month$/);
  if (monthly) return `${money(value)} ${monthly[1]} al mes`;
  if (unit === "ratio") return `${formatNumber(value * 100, 2)} %`;
  const perYear = unit.match(/^ratio per year(?:, (.+))?$/);
  if (perYear) {
    const q = perYear[1] ? QUALIFIERS[perYear[1]] ?? perYear[1] : null;
    return `${formatNumber(value * 100, 2)} % al año${q ? `, ${q}` : ""}`;
  }
  if (unit === "years") return `${formatNumber(value, 0)} años`;
  const cf = unit.match(/^years \(0 = no limit\); (.+)$/);
  if (cf) return carryforward(cf[1]);
  return `${formatNumber(value, 4)} ${unit}`;
}
