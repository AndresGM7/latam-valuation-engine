/**
 * TypeScript client for the latam-valuation-engine FastAPI backend.
 *
 * Endpoints (per the OpenAPI exposed by the Python backend):
 *   GET  /api/v1/health
 *   POST /api/v1/valuation/wacc
 *   POST /api/v1/valuation/dcf
 *   GET  /api/v1/valuation/macro/{country}
 *   POST /api/v1/canvas/plan
 *   GET  /api/v1/canvas/countries
 *   GET  /api/v1/canvas/industries
 *
 * The base URL is read from VITE_API_BASE_URL when set, otherwise
 * defaults to http://localhost:8000 during development.
 */

export type Country = "CO" | "AR" | "MX" | "CL" | "BR" | "PE" | "US";

export interface HealthResponse {
  status: string;
  version: string;
  service: string;
}

/**
 * Request payload for POST /api/v1/valuation/wacc.
 *
 * NOTE: The current backend (src/api/schemas/__init__.py) only reads
 * `country`, `beta_unlevered`, and `debt_to_total_capital_pct` from this
 * payload — the remaining defaults are pulled server-side from
 * `DEFAULTS_2026`. We send only the fields the backend accepts to avoid
 * spurious 422s; richer inputs can be added when the backend schema grows.
 */
export interface WACCRequest {
  country: Country;
  beta_unlevered: number;
  debt_to_total_capital_pct: number;
}

export interface WACCResponse {
  country: Country;
  cost_of_equity_pct: number;
  cost_of_debt_after_tax_pct: number;
  wacc_pct: number;
  country_risk_premium_applied_pct: number;
  components: Record<string, number | string>;
}

export interface DCFRequest {
  country: Country;
  flujos_base: number[];
  inversion_inicial: number;
  beta_unlevered: number;
  debt_to_total_capital_pct: number;
  n_iterations: number;
  growth_revenue_pesimista: number;
  growth_revenue_probable: number;
  growth_revenue_optimista: number;
  growth_costs_pesimista: number;
  growth_costs_probable: number;
  growth_costs_optimista: number;
  seed?: number | null;
}

export interface DCFResponse {
  country: Country;
  flujos_base: number[];
  wacc_pct: number;
  cost_of_equity_pct: number;
  vpn_mean: number;
  vpn_std: number;
  vpn_p05: number;
  vpn_p50: number;
  vpn_p95: number;
  prob_vpn_positivo: number;
  prob_tir_supera_wacc: number;
  tir_proyecto_mean: number | null;
  tir_share_without_unique_root: number;
  n_iterations: number;
}

export interface MacroResponse {
  country: Country;
  as_of: string;
  inflation_yoy_pct: number;
  inflation_expectations_1y_pct: number;
  inflation_expectations_2y_pct: number;
  reference_rate_pct: number;
  embi_spread_bps: number;
  country_risk_premium_pct: number;
  equity_risk_premium_pct: number;
  fx_rate_to_usd: number;
  fx_volatility_30d_pct: number;
  unemployment_pct: number;
  gdp_growth_yoy_pct: number;
  min_wage_local: number;
  tax_rate_corp_pct: number;
  debt_to_gdp_pct: number;
  source: string;
}

/** GET /api/v1/canvas/countries */
export interface CountrySummary {
  country: string;
  name: string;
  currency: string;
  reviewed: string;
}

export interface PlanCheck {
  code: string;
  level: "notice" | "context";
  message: string;
  reference: string | null;
  values: Record<string, number | string>;
}

export interface PlanSensitivity {
  driver: string;
  low: string;
  high: string;
  npv_low: number;
  npv_high: number;
  swing: number;
}

export interface PlanLedgerEntry {
  name: string;
  value: number;
  unit: string;
  kind: string;
  source: string | null;
  as_of: string | null;
  note: string | null;
}

export interface PlanSimulation {
  iterations: number;
  npv_mean: number;
  npv_std: number;
  npv_percentiles: { p5: number; p25: number; p50: number; p75: number; p95: number };
  share_npv_positive: number;
  share_npv_positive_interval: [number, number];
  share_owners_npv_positive: number;
  project_irr_median: number | null;
  share_project_irr_unique: number;
}

/** Heuristic 0-100 score of the plan's own numbers; each part goes from 0 to 1. */
export interface BusinessModelFit {
  score: number;
  contribution_margin: number;
  fixed_cost_coverage: number;
}

export interface PlanMetrics {
  net_present_value: number;
  owners_net_present_value: number;
  wacc: number;
  project_irr: number | null;
  project_irr_status: string;
  initial_outlay: number;
  debt: number;
  equity: number;
  peak_funding_need: number;
  payback_year: number | null;
  units_year1: number;
  payroll_year1: Record<"production" | "admin" | "sales", number>;
  units_per_day_year1: number;
  unit_margin_year1: number;
  break_even_units_year1: number | null;
  operating_margin_last_year: number | null;
  terminal_value_share: number | null;
  survival_weighted_npv: number | null;
  business_model_fit: BusinessModelFit;
}

/** POST /api/v1/canvas/plan (src/core/canvas/analysis.py, Evaluation.to_dict). */
export interface PlanEvaluation {
  business_name: string;
  country: string;
  currency: string;
  disclaimer: string;
  assumptions: {
    first_year: number;
    inflation_rates: number[];
    tax_rates: number[];
    employer_cost_factor: number;
    terminal_growth: number;
    useful_life: Record<string, number>;
    loss_carryforward: { years: number | null; cap_share: number; indexed: boolean } | null;
  };
  yearly: {
    units: number[];
    revenue: number[];
    operating_profit: number[];
    net_income: number[];
    capital_expenditure: number[];
    free_cash_flow: number[];
    investor_cash_flow: number[];
  };
  metrics: PlanMetrics;
  simulation: PlanSimulation | null;
  sensitivity: PlanSensitivity[];
  checks: PlanCheck[];
  ledger: PlanLedgerEntry[];
}

/** A readable message from a FastAPI error body (a string, or pydantic's list of problems). */
export function describeApiError(error: unknown): string {
  if (error instanceof ApiError) {
    const detail = (error.detail as { detail?: unknown } | null)?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join(" › ")}: ${d.msg ?? ""}`)
        .join(" · ");
    }
    return error.message;
  }
  return error instanceof Error ? error.message : String(error);
}

const BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ??
  "http://localhost:8000";

const API_PREFIX = "/api/v1";

class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(message: string, status: number, detail: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const url = `${BASE_URL}${API_PREFIX}${path}`;
  const headers = {
    "Content-Type": "application/json",
    Accept: "application/json",
    ...(init?.headers ?? {}),
  };

  const response = await fetch(url, { ...init, headers });

  if (!response.ok) {
    let detail: unknown;
    try {
      detail = await response.json();
    } catch {
      detail = await response.text();
    }
    throw new ApiError(
      `API ${init?.method ?? "GET"} ${path} failed: ${response.status} ${response.statusText}`,
      response.status,
      detail,
    );
  }

  return (await response.json()) as T;
}

export const api = {
  baseUrl: BASE_URL,

  health(): Promise<HealthResponse> {
    return request<HealthResponse>("/health", { method: "GET" });
  },

  computeWacc(req: WACCRequest): Promise<WACCResponse> {
    return request<WACCResponse>("/valuation/wacc", {
      method: "POST",
      body: JSON.stringify(req),
    });
  },

  computeDcf(req: DCFRequest): Promise<DCFResponse> {
    return request<DCFResponse>("/valuation/dcf", {
      method: "POST",
      body: JSON.stringify(req),
    });
  },

  getMacro(country: Country): Promise<MacroResponse> {
    return request<MacroResponse>(`/valuation/macro/${country}`, {
      method: "GET",
    });
  },

  listCountries(): Promise<CountrySummary[]> {
    return request<CountrySummary[]>("/canvas/countries", { method: "GET" });
  },

  listIndustries(): Promise<string[]> {
    return request<string[]>("/canvas/industries", { method: "GET" });
  },

  evaluatePlan(questionnaire: Record<string, unknown>, iterations = 2000, seed = 0): Promise<PlanEvaluation> {
    return request<PlanEvaluation>(`/canvas/plan?iterations=${iterations}&seed=${seed}`, {
      method: "POST",
      body: JSON.stringify(questionnaire),
    });
  },
};

export { ApiError };
