// Contract check between the wizard and the engine.
//
// Compiles src/lib/plan.ts with the project's TypeScript, builds the request
// body for two sample plans with the same toQuestionnaire() the wizard uses,
// and sends each one to POST /api/v1/canvas/plan. Fails when the engine
// rejects a body or when the answer lacks a field the results page reads.
//
//   node scripts/check-plan.mjs http://localhost:8000
//   node scripts/check-plan.mjs --print        (bodies only, no request)

import { readFileSync, writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import ts from "typescript";

const here = fileURLToPath(new URL(".", import.meta.url));
const source = readFileSync(join(here, "../src/lib/plan.ts"), "utf8");
const compiled = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const workDir = mkdtempSync(join(tmpdir(), "check-plan-"));
const modulePath = join(workDir, "plan.mjs");
writeFileSync(modulePath, compiled);
const { EMPTY_PLAN, RELATION_PRESETS, ROTATION_PRESETS, planProblems, toQuestionnaire } = await import(
  pathToFileURL(modulePath).href
);
// The Spanish check messages, rebuilt from each answer below.
for (const name of ["format", "checkMessages"]) {
  const code = ts.transpileModule(readFileSync(join(here, `../src/lib/${name}.ts`), "utf8"), {
    compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
  }).outputText.replace(/from "\.\/format"/g, 'from "./format.mjs"');
  writeFileSync(join(workDir, `${name}.mjs`), code);
}
const { checkMessage } = await import(pathToFileURL(join(workDir, "checkMessages.mjs")).href);

const personal = RELATION_PRESETS.personal;
const frequent = ROTATION_PRESETS.fairly_frequent;
const fullPlan = {
  ...EMPTY_PLAN,
  first_year: 2027,
  segment_size: 40000,
  segment_source: "Sample: households within 2 km of the shop",
  penetration_min_pct: 0.5,
  penetration_max_pct: 1.5,
  penetration_ceiling_pct: 6,
  growth_min_pct: 0,
  growth_mode_pct: 10,
  growth_max_pct: 25,
  purchases_per_customer_per_year: 12,
  capacity_units_per_year: 20000,
  start_month: 4,
  seasonality: [0.8, 0.7, 0.8, 0.8, 1, 1.4, 1, 0.8, 0.8, 0.9, 1.2, 1.8],
  price: 18000,
  variable_cost_pct: 45,
  assets: [
    { name: "Oven", asset_class: "machinery", area: "production", quantity: 1, unit_cost: 25000000 },
    { name: "Laptop", asset_class: "computers", area: "admin", quantity: 1, unit_cost: 3500000 },
  ],
  staff: [
    { title: "Baker", area: "production", headcount: 2, monthly_salary: 1900000 },
    { title: "Manager", area: "admin", headcount: 1, monthly_salary: 3200000 },
  ],
  admin_monthly: 1500000,
  sales_monthly: 300000,
  marketing_monthly: 500000,
  distribution_cost_pct: 8,
  credit_sales_pct: personal.share * 100,
  receivable_days: [personal.min_days, personal.max_days],
  credit_purchases_pct: personal.share * 100,
  payable_days: [personal.min_days, personal.max_days],
  inventory_days: [frequent.min_days, frequent.max_days],
  debt_pct: 40,
  loan_rate_pct: 24,
  required_return_pct: 30,
};
// The smallest plan the form accepts: no first year, industry, capacity, assets or staff.
const minimalPlan = {
  ...EMPTY_PLAN,
  segment_size: 5000,
  segment_source: "Sample",
  penetration_min_pct: 1,
  penetration_max_pct: 2,
  penetration_ceiling_pct: 10,
  price: 50,
  variable_cost_pct: 30,
  required_return_pct: 25,
};

const samples = [
  {
    label: "full plan, Colombia, with industry",
    body: toQuestionnaire({ business_name: "Sample bakery", country: "CO", horizon_years: 5, industry: "Food Processing" }, fullPlan),
    plan: fullPlan,
  },
  {
    label: "minimal plan, Mexico",
    body: toQuestionnaire({ business_name: "", country: "MX", horizon_years: 20, industry: "" }, minimalPlan),
    plan: minimalPlan,
  },
];

// The highest or lowest value the form accepts for each field: the engine must accept them too.
const edgePlan = {
  ...fullPlan,
  first_year: 2100,
  penetration_min_pct: 100,
  penetration_max_pct: 100,
  penetration_ceiling_pct: 100,
  growth_min_pct: -99.9,
  growth_mode_pct: 0,
  growth_max_pct: 1000,
  price_uncertainty_pct: 99.9,
  variable_cost_pct: 100,
  distribution_cost_pct: 99.9,
  credit_sales_pct: 100,
  receivable_days: [360, 360],
  payable_days: [0, 360],
  inventory_days: [0, 0],
  debt_pct: 99.9,
  loan_rate_pct: 499.9,
  required_return_pct: 499.9,
  assets: [{ name: "Unused", asset_class: "buildings", area: "sales", quantity: 0, unit_cost: 0 }],
  staff: [{ title: "Vacant", area: "sales", headcount: 0, monthly_salary: 1 }],
};
// The repository's example sets a reference sector and an industry, which reach the checks the samples above do not.
const example = JSON.parse(readFileSync(join(here, "../../examples/questionnaire_lunch_shop_co.json"), "utf8"));
samples.push({
  label: "edge values, Argentina",
  body: toQuestionnaire({ business_name: "x".repeat(600), country: "AR", horizon_years: 1, industry: "" }, edgePlan),
  plan: edgePlan,
});

for (const s of samples) {
  if (!s.plan) continue;
  const problems = planProblems(s.plan);
  if (problems.length) throw new Error(`${s.label}: the form itself rejects the sample: ${problems.join(" ")}`);
}

// One field out of the engine's bounds at a time: the form must stop each before sending.
const rejected = {
  first_year: { first_year: 2101 },
  segment_size: { segment_size: 0.4 },
  segment_source: { segment_source: "x".repeat(501) },
  penetration_min: { penetration_min_pct: -1 },
  penetration_ceiling: { penetration_max_pct: 101, penetration_ceiling_pct: 101 },
  growth_low: { growth_min_pct: -100, growth_mode_pct: -100, growth_max_pct: -100 },
  growth_high: { growth_min_pct: 1001, growth_mode_pct: 1001, growth_max_pct: 1001 },
  purchases: { purchases_per_customer_per_year: 0 },
  capacity: { capacity_units_per_year: -1 },
  price: { price: 1e15 + 1e3 },
  price_uncertainty: { price_uncertainty_pct: 100 },
  variable_cost: { variable_cost_pct: 101 },
  asset_quantity: { assets: [{ name: "a", asset_class: "machinery", area: "production", quantity: -1, unit_cost: 1 }] },
  asset_name: { assets: [{ name: "a".repeat(501), asset_class: "machinery", area: "production", quantity: 1, unit_cost: 1 }] },
  role_salary: { staff: [{ title: "r", area: "admin", headcount: 1, monthly_salary: 0 }] },
  admin: { admin_monthly: -1 },
  distribution: { distribution_cost_pct: 100 },
  credit_sales: { credit_sales_pct: 101 },
  receivable_days: { receivable_days: [0, 361] },
  payable_days: { payable_days: [-1, 0] },
  debt: { debt_pct: -1 },
  loan_rate: { loan_rate_pct: 500 },
  required_return: { required_return_pct: 500 },
};
for (const [name, change] of Object.entries(rejected)) {
  if (planProblems({ ...fullPlan, ...change }).length === 0) throw new Error(`the form accepts ${name} out of the engine's bounds`);
}

if (process.argv[2] === "--print" || !process.argv[2]) {
  console.log(JSON.stringify(samples.map((s) => s.body), null, 2));
  process.exit(0);
}

const base = process.argv[2].replace(/\/$/, "");
samples.push({ label: "repository example, Colombia, with reference sector", body: example, plan: null });

// Every figure the engine prints in English must reach the Spanish text (12,345.6 there is 12.345,6 here).
const englishNumbers = (t) => (t.match(/\d[\d,]*(?:\.\d+)?/g) ?? []).map((x) => Number(x.replace(/,/g, "")));
const spanishNumbers = (t) => (t.match(/\d[\d.]*(?:,\d+)?/g) ?? []).map((x) => Number(x.replace(/\./g, "").replace(",", ".")));
// Python and JavaScript may round a midpoint differently: one unit of the last shown digit apart is the same figure.
const sameFigure = (a, b) => Math.abs(a - b) <= 0.11 || (Math.abs(a) >= 100 && Math.abs(a - b) <= 1);
const metricKeys = [
  "net_present_value", "owners_net_present_value", "wacc", "peak_funding_need", "payback_year", "break_even_units_year1",
  "units_year1", "units_per_day_year1", "payroll_year1", "terminal_value_share", "survival_weighted_npv",
  "business_model_fit",
];
const simulationKeys = ["iterations", "npv_percentiles", "share_npv_positive", "share_npv_positive_interval", "share_owners_npv_positive"];
const required = ["disclaimer", "currency", "assumptions", "yearly", "metrics", "simulation", "sensitivity", "checks", "ledger"];
let failed = false;
for (const s of samples) {
  const resp = await fetch(`${base}/api/v1/canvas/plan?iterations=200&seed=0`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(s.body),
  });
  const text = await resp.text();
  if (!resp.ok) {
    console.error(`FAIL ${s.label}: HTTP ${resp.status} ${text.slice(0, 800)}`);
    failed = true;
    continue;
  }
  const data = JSON.parse(text);
  const missing = required.filter((k) => !(k in data));
  // Fields the results page reads one by one.
  for (const k of metricKeys) if (!(k in (data.metrics ?? {}))) missing.push(`metrics.${k}`);
  for (const k of simulationKeys) if (!(k in (data.simulation ?? {}))) missing.push(`simulation.${k}`);
  const fit = data.metrics?.business_model_fit ?? {};
  for (const k of ["contribution_margin", "fixed_cost_coverage"]) {
    if (!(typeof fit[k] === "number" && fit[k] >= 0 && fit[k] <= 1)) missing.push(`metrics.business_model_fit.${k} in [0, 1]`);
  }
  if (!(typeof fit.score === "number" && Math.abs(fit.score - 50 * (fit.contribution_margin + fit.fixed_cost_coverage)) < 1e-9)) {
    missing.push("metrics.business_model_fit.score = mean of its parts x 100");
  }
  for (const k of ["units", "revenue", "operating_profit", "capital_expenditure", "free_cash_flow"]) {
    if (!Array.isArray(data.yearly?.[k])) missing.push(`yearly.${k}`);
  }
  for (const c of data.checks ?? []) {
    const text = checkMessage(c, data.currency, data.country);
    const lost = englishNumbers(c.message).filter((x) => !spanishNumbers(text).some((y) => sameFigure(x, y)));
    if (/undefined|NaN|—/.test(text) || text === c.message || lost.length) {
      missing.push(`Spanish message of ${c.code} (figures of the English text not found: ${lost.join(", ")}): ${text.slice(0, 160)}`);
    }
  }
  if (s.plan && s.plan.capacity_units_per_year > 0 && !("capacity_units_per_year" in s.body.market)) missing.push("body market.capacity_units_per_year");
  if (s.plan && s.plan.seasonality.some((w) => w !== s.plan.seasonality[0]) && !Array.isArray(s.body.market.seasonality)) missing.push("body market.seasonality");
  if (s.plan && s.plan.start_month !== 1 && s.body.start_month !== s.plan.start_month) missing.push("body start_month");
  if (s.plan && s.plan.seasonality.every((w) => w === s.plan.seasonality[0]) && "seasonality" in s.body.market) missing.push("a flat season is not sent");
  const so = data.solidity;
  const n = data.yearly.revenue.length;
  const lens = { loan: ["payment", "interest", "principal"], costs: ["cost_of_goods_sold", "payroll", "other_operating", "distribution", "depreciation", "interest", "taxes", "net_income"], ratios: ["gross_margin", "operating_margin", "net_margin", "interest_coverage", "debt_service_coverage"] };
  for (const [block, keys] of Object.entries(lens)) {
    for (const k of keys) if (!Array.isArray(so?.[block]?.[k]) || so[block][k].length !== n) missing.push(`solidity.${block}.${k} with ${n} entries`);
  }
  if (!Array.isArray(so?.loan?.balance) || so.loan.balance.length !== n + 1) missing.push("solidity.loan.balance with n+1 entries");
  for (const k of ["price_index", "business", "business_real", "owners", "owners_real"]) {
    if (!Array.isArray(so?.value?.[k]) || so.value[k].length !== n + 1) missing.push(`solidity.value.${k} with n+1 entries`);
  }
  if (!Array.isArray(so?.inflation) || !so.inflation.some((r) => r.shift === 0)) missing.push("solidity.inflation with the central row");
  for (let t = 0; t < n; t++) {
    const parts = lens.costs.slice(0, 7).reduce((a, k) => a + so.costs[k][t], 0) + so.costs.net_income[t];
    if (Math.abs(parts - data.yearly.revenue[t]) > 1e-6 * Math.max(1, Math.abs(data.yearly.revenue[t]))) missing.push(`solidity.costs of year ${t + 1} add up to the sales`);
  }
  const mo = data.monthly;
  const monthsExpected = data.yearly.revenue.length * 12 + 1;
  for (const k of ["calendar_month", "revenue", "operating_cash_flow", "free_cash_flow", "cumulative_cash"]) {
    const want = k === "calendar_month" ? monthsExpected - 1 : monthsExpected;
    if (!Array.isArray(mo?.[k]) || mo[k].length !== want) missing.push(`monthly.${k} with ${want} entries`);
  }
  if (mo && !(mo.peak_funding_need >= data.metrics.peak_funding_need - 1e-6)) missing.push("monthly low is not above the yearly low");
  if (missing.length) {
    console.error(`FAIL ${s.label}: answer lacks ${missing.join(", ")}`);
    failed = true;
    continue;
  }
  console.log(
    `ok   ${s.label}: ${data.currency}, ${data.yearly.revenue.length} years, NPV ${Math.round(data.metrics.net_present_value)}, ` +
      `${data.checks.length} checks, ${data.ledger.length} ledger rows`,
  );
}
process.exit(failed ? 1 : 0);
