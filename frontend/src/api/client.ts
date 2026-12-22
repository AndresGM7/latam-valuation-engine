/**
 * TypeScript client for the latam-valuation-engine FastAPI backend.
 *
 * Endpoints the wizard calls (the API serves others, such as /valuation/*):
 *   POST /api/v1/canvas/plan
 *   GET  /api/v1/canvas/countries
 *   GET  /api/v1/canvas/industries
 * `health()` is kept for smoke checks; the wizard does not call it.
 *
 * The base URL is read from VITE_API_BASE_URL when set, otherwise
 * defaults to http://localhost:8000 during development.
 */

export interface HealthResponse {
  status: string;
  version: string;
  service: string;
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
  peak_funding_monthly_percentiles?: Record<"p5" | "p25" | "p50" | "p75" | "p95", number>;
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
  peak_funding_need_monthly: number;
  peak_funding_month: number;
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

/** What the plan says about its own strength (src/core/canvas/solidity.py). Years are 1..n; value series run from year 0. */
export interface PlanSolidity {
  loan: { disbursed: number; rate: number; balance: number[]; payment: number[]; interest: number[]; principal: number[] };
  costs: {
    cost_of_goods_sold: number[];
    payroll: number[];
    other_operating: number[];
    distribution: number[];
    depreciation: number[];
    interest: number[];
    taxes: number[];
    net_income: number[];
  };
  value: { price_index: number[]; business: number[]; business_real: number[]; owners: number[]; owners_real: number[] };
  ratios: {
    gross_margin: (number | null)[];
    operating_margin: (number | null)[];
    net_margin: (number | null)[];
    interest_coverage: (number | null)[];
    debt_service_coverage: (number | null)[];
  };
  inflation: { shift: number; average_inflation: number; npv_rates_as_stated: number; npv_rates_adjusted: number | null }[];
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
  monthly: {
    calendar_month: number[];
    revenue: number[];
    operating_cash_flow: number[];
    free_cash_flow: number[];
    cumulative_cash: number[];
    peak_funding_need: number;
    peak_funding_month: number;
  };
  solidity: PlanSolidity;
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
