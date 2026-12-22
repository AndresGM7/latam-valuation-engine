/**
 * Financial-plan answers of the wizard and their translation into the
 * questionnaire accepted by POST /api/v1/canvas/plan
 * (src/core/canvas/questionnaire.py).
 *
 * Percentages are kept as percentages in the form (5 = 5%) and sent as
 * ratios (0.05). Penetration, its ceiling and customer growth have no
 * default: nobody publishes the share of a market a new business wins, so
 * the entrepreneur states them and the simulation varies them.
 *
 * No JSX here, so the translation can be checked with plain Node
 * (frontend/scripts/check-plan.mjs).
 */

// Limits of src/core/canvas/questionnaire.py.
export const MAX_TEXT = 500;
export const MAX_ITEMS = 50;
const MAX_COUNT = 10_000_000_000;
const MAX_AMOUNT = 1e15;

export type CountryCode = "CO" | "MX" | "AR" | "CL" | "PE" | "BR";
export type AssetClass = "buildings" | "machinery" | "furniture" | "vehicles" | "computers";
export type Area = "production" | "admin" | "sales";

export interface PlanAsset {
  name: string;
  asset_class: AssetClass;
  area: Area;
  quantity: number;
  unit_cost: number;
}

export interface PlanRole {
  title: string;
  area: Area;
  headcount: number;
  monthly_salary: number;
}

export interface PlanAnswers {
  first_year: number | null;
  start_month: number; // 1 = January
  seasonality: number[]; // 12 weights, January first
  segment_size: number;
  segment_source: string;
  penetration_min_pct: number;
  penetration_max_pct: number;
  penetration_ceiling_pct: number;
  growth_min_pct: number;
  growth_mode_pct: number;
  growth_max_pct: number;
  purchases_per_customer_per_year: number;
  capacity_units_per_year: number; // 0 = not stated
  price: number;
  price_uncertainty_pct: number;
  variable_cost_pct: number;
  assets: PlanAsset[];
  staff: PlanRole[];
  admin_monthly: number;
  sales_monthly: number;
  marketing_monthly: number;
  distribution_cost_pct: number;
  credit_sales_pct: number;
  receivable_days: [number, number];
  credit_purchases_pct: number;
  payable_days: [number, number];
  inventory_days: [number, number];
  debt_pct: number;
  loan_rate_pct: number;
  required_return_pct: number;
}

export const EMPTY_PLAN: PlanAnswers = {
  first_year: null,
  start_month: 1,
  seasonality: Array<number>(12).fill(1),
  segment_size: 0,
  segment_source: "",
  penetration_min_pct: 0,
  penetration_max_pct: 0,
  penetration_ceiling_pct: 0,
  growth_min_pct: 0,
  growth_mode_pct: 0,
  growth_max_pct: 0,
  purchases_per_customer_per_year: 1,
  capacity_units_per_year: 0,
  price: 0,
  price_uncertainty_pct: 15,
  variable_cost_pct: 0,
  assets: [],
  staff: [],
  admin_monthly: 0,
  sales_monthly: 0,
  marketing_monthly: 0,
  distribution_cost_pct: 0,
  credit_sales_pct: 0,
  receivable_days: [0, 0],
  credit_purchases_pct: 0,
  payable_days: [0, 0],
  inventory_days: [0, 0],
  debt_pct: 0,
  loan_rate_pct: 0,
  required_return_pct: 0,
};

/**
 * Payment terms the 2016 workshop attached to each kind of relationship
 * (src/core/canvas/workshop_2016.py, WORKSHOP_2016_TABLES). They are the
 * workshop author's presets, not measurements.
 */
export const RELATION_PRESETS: Record<string, { min_days: number; max_days: number; share: number }> = {
  personal: { min_days: 20, max_days: 30, share: 0.6 },
  dedicated_personal: { min_days: 15, max_days: 60, share: 0.5 },
  self_service: { min_days: 1, max_days: 5, share: 0.3 },
  automated: { min_days: 1, max_days: 4, share: 0.15 },
  communities: { min_days: 1, max_days: 10, share: 0.15 },
};

/**
 * The workshop profile each canvas relationship type proposes. Co-creation
 * has no profile in the workshop, so its collection terms are typed in.
 */
export const RELATIONSHIP_PRESET: Record<string, string | null> = {
  personal_assistance: "personal",
  dedicated_personal_assistance: "dedicated_personal",
  self_service: "self_service",
  automated: "automated",
  community: "communities",
  co_creation: null,
};

export const ROTATION_PRESETS: Record<string, { min_days: number; max_days: number }> = {
  very_frequent: { min_days: 1, max_days: 10 },
  fairly_frequent: { min_days: 10, max_days: 20 },
  infrequent: { min_days: 10, max_days: 30 },
};

/** Problems the backend would reject, in the words the form shows. */
export function planProblems(plan: PlanAnswers): string[] {
  const problems: string[] = [];
  const add = (ok: boolean, message: string) => {
    if (!ok) problems.push(message);
  };
  const within = (v: number, low: number, high: number) => Number.isFinite(v) && v >= low && v <= high;
  const text = (v: string) => v.trim().length <= MAX_TEXT;

  add(plan.first_year === null || within(plan.first_year, 2000, 2100), "El año 1 va de 2000 a 2100.");
  add(Number.isInteger(plan.start_month) && within(plan.start_month, 1, 12), "El mes de inicio va de 1 (enero) a 12 (diciembre).");
  add(
    plan.seasonality.length === 12 && plan.seasonality.every((w) => within(w, 0, 1_000_000)) && plan.seasonality.some((w) => w > 0),
    "La estacionalidad necesita 12 pesos mensuales, de 0 a 1.000.000, y al menos un mes con peso mayor que cero.",
  );
  add(Number.isInteger(plan.segment_size) && within(plan.segment_size, 1, MAX_COUNT), "Indica cuántas personas o empresas hay en tu segmento (un número entero positivo).");
  add(plan.segment_source.trim().length >= 3 && text(plan.segment_source), "Indica de dónde sale el tamaño del segmento (de 3 a 500 caracteres).");
  add(
    within(plan.penetration_min_pct, 0, 100) && within(plan.penetration_max_pct, 0, 100) && plan.penetration_ceiling_pct > 0 && plan.penetration_ceiling_pct <= 100,
    "Las penetraciones van de 0 % a 100 %, y el techo debe ser mayor que cero.",
  );
  add(plan.penetration_min_pct <= plan.penetration_max_pct, "La penetración mínima del año 1 no puede superar la máxima.");
  add(plan.penetration_max_pct <= plan.penetration_ceiling_pct, "La penetración máxima del año 1 no puede superar el techo.");
  add(
    [plan.growth_min_pct, plan.growth_mode_pct, plan.growth_max_pct].every((g) => Number.isFinite(g) && g > -100 && g <= 1000),
    "El crecimiento anual va de más de −100 % a 1.000 %.",
  );
  add(plan.growth_min_pct <= plan.growth_mode_pct && plan.growth_mode_pct <= plan.growth_max_pct, "El crecimiento debe cumplir mínimo ≤ más probable ≤ máximo.");
  add(plan.purchases_per_customer_per_year > 0 && plan.purchases_per_customer_per_year <= 1e6, "Las compras por cliente al año deben ser mayores que cero.");
  add(within(plan.capacity_units_per_year, 0, MAX_AMOUNT), "La capacidad no puede ser negativa (0 = sin límite indicado).");
  add(plan.price > 0 && plan.price <= MAX_AMOUNT, "El precio por unidad debe ser mayor que cero.");
  add(plan.price_uncertainty_pct >= 0 && plan.price_uncertainty_pct < 100, "La incertidumbre del precio va de 0 % a menos de 100 %.");
  add(within(plan.variable_cost_pct, 0, 100), "El costo variable va de 0 % a 100 % del precio.");
  add(
    plan.assets.every((a) => text(a.name) && Number.isInteger(a.quantity) && within(a.quantity, 0, 1_000_000) && within(a.unit_cost, 0, MAX_AMOUNT)),
    "Cada activo necesita una cantidad entera y un costo que no sean negativos.",
  );
  add(
    plan.staff.every((r) => text(r.title) && Number.isInteger(r.headcount) && within(r.headcount, 0, 1_000_000) && r.monthly_salary > 0 && r.monthly_salary <= MAX_AMOUNT),
    "Cada cargo necesita un número entero de personas y un salario mensual mayor que cero.",
  );
  add(
    [plan.admin_monthly, plan.sales_monthly, plan.marketing_monthly].every((v) => within(v, 0, MAX_AMOUNT)),
    "Los gastos mensuales no pueden ser negativos.",
  );
  add(plan.distribution_cost_pct >= 0 && plan.distribution_cost_pct < 100, "La distribución y las comisiones van de 0 % a menos de 100 % de las ventas.");
  add(within(plan.credit_sales_pct, 0, 100) && within(plan.credit_purchases_pct, 0, 100), "Las ventas y compras a crédito van de 0 % a 100 %.");
  for (const [label, range] of [
    ["cobro", plan.receivable_days],
    ["pago", plan.payable_days],
    ["inventario", plan.inventory_days],
  ] as const) {
    add(
      Number.isInteger(range[0]) && Number.isInteger(range[1]) && 0 <= range[0] && range[0] <= range[1] && range[1] <= 360,
      `Los días de ${label} son enteros y cumplen 0 ≤ mínimo ≤ máximo ≤ 360.`,
    );
  }
  add(plan.debt_pct >= 0 && plan.debt_pct < 100, "La deuda va de 0 % a menos del 100 % de la inversión inicial.");
  add(plan.loan_rate_pct >= 0 && plan.loan_rate_pct < 500, "La tasa del préstamo va de 0 % a menos de 500 %.");
  add(plan.required_return_pct > 0 && plan.required_return_pct < 500, "Indica el retorno anual que exiges como dueño (mayor que 0 % y menor que 500 %).");
  add(plan.assets.length <= MAX_ITEMS && plan.staff.length <= MAX_ITEMS, "Como máximo 50 activos y 50 cargos.");
  return problems;
}

const ratio = (pct: number) => pct / 100;

export interface QuestionnaireIdentity {
  business_name: string;
  country: CountryCode;
  horizon_years: number;
  industry: string;
}

/** The JSON body of POST /api/v1/canvas/plan. */
export function toQuestionnaire(identity: QuestionnaireIdentity, plan: PlanAnswers): Record<string, unknown> {
  return {
    business_name: identity.business_name.trim().slice(0, MAX_TEXT) || "Sin nombre",
    country: identity.country,
    horizon_years: Math.max(3, Math.min(10, Math.round(identity.horizon_years))),
    ...(plan.first_year ? { first_year: plan.first_year } : {}),
    ...(plan.start_month !== 1 ? { start_month: plan.start_month } : {}),
    ...(identity.industry ? { industry: identity.industry } : {}),
    market: {
      segment_size: Math.round(plan.segment_size),
      segment_source: plan.segment_source.trim(),
      penetration_year1_min: ratio(plan.penetration_min_pct),
      penetration_year1_max: ratio(plan.penetration_max_pct),
      penetration_ceiling: ratio(plan.penetration_ceiling_pct),
      yearly_growth_min: ratio(plan.growth_min_pct),
      yearly_growth_mode: ratio(plan.growth_mode_pct),
      yearly_growth_max: ratio(plan.growth_max_pct),
      purchases_per_customer_per_year: plan.purchases_per_customer_per_year,
      ...(plan.capacity_units_per_year > 0 ? { capacity_units_per_year: plan.capacity_units_per_year } : {}),
      ...(plan.seasonality.every((w) => w === plan.seasonality[0]) ? {} : { seasonality: plan.seasonality }),
    },
    offer: {
      price: plan.price,
      price_uncertainty: ratio(plan.price_uncertainty_pct),
      variable_cost_share: ratio(plan.variable_cost_pct),
    },
    assets: plan.assets.map((a) => ({ ...a, name: a.name.trim() || "Activo" })),
    staff: plan.staff.map((r) => ({ ...r, title: r.title.trim() || "Cargo" })),
    overheads: {
      admin_monthly: plan.admin_monthly,
      sales_monthly: plan.sales_monthly,
      marketing_monthly: plan.marketing_monthly,
      distribution_cost_share: ratio(plan.distribution_cost_pct),
    },
    working_capital: {
      credit_sales_share: ratio(plan.credit_sales_pct),
      receivable_days: plan.receivable_days,
      credit_purchases_share: ratio(plan.credit_purchases_pct),
      payable_days: plan.payable_days,
      inventory_days: plan.inventory_days,
    },
    financing: {
      debt_share: ratio(plan.debt_pct),
      loan_rate: ratio(plan.loan_rate_pct),
      required_return: ratio(plan.required_return_pct),
    },
  };
}
