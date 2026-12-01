/**
 * Step 11 — Results of POST /api/v1/canvas/plan.
 *
 *   - disclaimer: an estimate built on the user's assumptions, not an appraisal
 *   - central case year by year and its key figures
 *   - simulated range of the net present value
 *   - one-at-a-time sensitivity (tornado chart)
 *   - checks against outside references, each with its source
 *   - ledger of the country parameters used
 *   - the three fit scores of the canvas
 */

import { Link, useLocation } from "react-router-dom";
import { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card, ProgressBar, StatTile } from "../ui";
import { CanvasBoard } from "../CanvasBoard";
import { Stepper } from "../Stepper";
import { decimalComma, formatNumber, money } from "../../lib/format";
import { checkMessage } from "../../lib/checkMessages";
import { BUSINESS_FIT_PARTS, type ScoreTile } from "../../lib/fit";
import { computeCanvasFitScores, type BusinessModel } from "../../lib/wizardStore";
import type { PlanEvaluation } from "../../api/client";

interface LocationState {
  plan: PlanEvaluation;
  model: BusinessModel;
}

const pct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined ? "—" : `${formatNumber(v * 100, digits)} %`;

const LEDGER_LABELS: Record<string, string> = {
  expected_inflation: "Inflación de largo plazo",
  corporate_tax_rate: "Impuesto de renta",
  employer_cost_factor: "Factor de costo del empleador",
  minimum_wage_monthly: "Salario mínimo mensual",
  terminal_growth: "Crecimiento después del horizonte",
  tax_loss_carryforward: "Compensación de pérdidas fiscales",
};

// Driver names as src/core/canvas/analysis.py writes them.
const DRIVER_LABELS: Record<string, string> = {
  "first-year penetration": "Penetración del año 1",
  "yearly growth of customers": "Crecimiento de clientes",
  price: "Precio",
  "variable cost share": "Costo variable",
  payroll: "Nómina",
  "required return of the owners": "Retorno exigido por los dueños",
};
const driverLabel = (name: string) => DRIVER_LABELS[name] ?? name;

function ledgerLabel(name: string): string {
  if (LEDGER_LABELS[name]) return LEDGER_LABELS[name];
  const [group, key] = name.split(".");
  if (group === "expected_inflation_path") return `Inflación esperada ${key}`;
  if (group === "corporate_tax_schedule") return `Impuesto de renta ${key}`;
  if (group === "depreciation_years") return `Vida útil: ${key}`;
  return name;
}

export function ResultsStep() {
  const location = useLocation();
  const state = location.state as LocationState | null;
  const fits = useMemo<ScoreTile[]>(
    () =>
      state
        ? [...computeCanvasFitScores(state.model), { fit_type: "business_model", score: state.plan.metrics.business_model_fit.score }]
        : [],
    [state],
  );

  if (!state) {
    return (
      <div className="card p-6 text-center">
        <p className="text-navy-600">No hay resultados todavía. Vuelve a la revisión para calcular el plan.</p>
        <Link to="/review" className="btn-primary mt-4">Ir a la revisión</Link>
      </div>
    );
  }

  const { plan } = state;
  const m = plan.metrics;
  const sim = plan.simulation;
  const cur = plan.currency;
  const years = plan.yearly.revenue.map((_, i) => i + 1);
  const central = m.net_present_value;
  const tornado = plan.sensitivity.map((row) => ({
    driver: driverLabel(row.driver),
    bajo: row.npv_low - central,
    alto: row.npv_high - central,
    label: `${decimalComma(row.low)} / ${decimalComma(row.high)}`,
  }));
  const checks = plan.checks.map((c) => ({ ...c, message: checkMessage(c, cur, plan.country) }));
  const notices = checks.filter((c) => c.level === "notice");
  const context = checks.filter((c) => c.level === "context");

  return (
    <div className="space-y-6">
      <div className="print:hidden">
        <Stepper current={11} />
      </div>
      <div className="card p-4 border-amber-200 bg-amber-50/40 print:hidden">
        <p className="text-sm text-amber-900">
          Estimación indicativa construida con los supuestos que diste. No es un avalúo ni una opinión de valor, y no sirve
          para fines judiciales, tributarios, contables ni de garantía.
        </p>
        <p className="text-xs text-amber-800 mt-1">{plan.disclaimer}</p>
      </div>

      <CanvasBoard plan={plan} model={state.model} fits={fits} />

      <div className="print:hidden space-y-6">
      <div>
        <h1 className="section-title">Plan de {plan.business_name}</h1>
        <p className="section-subtitle">
          {plan.country} · {cur} nominales · año 1 = {plan.assumptions.first_year} · costo de capital {pct(m.wacc, 2)}
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <StatTile label="Valor presente neto" value={`${money(central)} ${cur}`} tone={central >= 0 ? "accent" : "navy"} hint="Caso central, al costo de capital" />
        <StatTile label="Para los dueños" value={`${money(m.owners_net_present_value)} ${cur}`} hint="Lo que ponen y reciben, a su retorno exigido" />
        <StatTile label="Mayor faltante de caja" value={`${money(m.peak_funding_need)} ${cur}`} hint={m.payback_year ? `El flujo de caja libre acumulado deja de ser negativo en el año ${m.payback_year}` : "El flujo de caja libre acumulado sigue negativo al final del horizonte"} />
        <StatTile label="Unidades para cubrir costos fijos" value={m.break_even_units_year1 === null ? "sin margen" : money(Math.ceil(m.break_even_units_year1))} hint={`El caso central vende ${money(m.units_year1)} en el año 1 (${formatNumber(m.units_per_day_year1, 1)} por día)`} />
        <StatTile label="Peso del valor después del horizonte" value={pct(m.terminal_value_share, 0)} hint="Valor presente de lo que llega después del último año, sobre el de todos los flujos desde el año 1: depende de que el negocio siga" />
        <StatTile label="Ponderado por supervivencia" value={m.survival_weighted_npv === null ? "sin dato del país" : `${money(m.survival_weighted_npv)} ${cur}`} hint="Cada año pesa por la parte de empresas nuevas que siguen abiertas" />
      </div>

      <Card title="Caso central, año por año" subtitle={`Montos en ${cur} nominales. El año 0 es la inversión inicial.`}>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs uppercase text-navy-500 tracking-wider border-b border-navy-100">
                <th className="py-2">Línea</th>
                <th className="py-2 text-right">Año 0</th>
                {years.map((y) => <th key={y} className="py-2 text-right">Año {y}</th>)}
              </tr>
            </thead>
            <tbody className="font-mono">
              {[
                ["Unidades vendidas", [null, ...plan.yearly.units]],
                ["Ingresos", [null, ...plan.yearly.revenue]],
                ["Utilidad operativa", [null, ...plan.yearly.operating_profit]],
                ["Inversión en activos", plan.yearly.capital_expenditure],
                ["Flujo de caja libre", plan.yearly.free_cash_flow],
              ].map(([label, values]) => (
                <tr key={label as string} className="border-b border-navy-50">
                  <td className="py-2 font-sans">{label as string}</td>
                  {(values as (number | null)[]).map((v, i) => (
                    <td key={i} className={`py-2 text-right ${v !== null && v < 0 ? "text-red-600" : ""}`}>{v === null ? "" : money(v)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {sim && (
        <Card title="Rango simulado" subtitle={`Valor presente neto en ${cur}, en ${money(sim.iterations)} escenarios con penetración, crecimiento, precio y plazos de pago al azar dentro de los rangos que diste.`}>
          <div className="overflow-x-auto mb-4">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-xs uppercase text-navy-500 tracking-wider border-b border-navy-100">
                  {(["p5", "p25", "p50", "p75", "p95"] as const).map((k) => (
                    <th key={k} className="py-2 px-2 text-right">{k === "p50" ? "Mediana" : `Percentil ${k.slice(1)}`}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="font-mono">
                <tr>
                  {(["p5", "p25", "p50", "p75", "p95"] as const).map((k) => (
                    <td key={k} className="py-2 px-2 text-right whitespace-nowrap">{money(sim.npv_percentiles[k])}</td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
          <ProgressBar
            value={sim.share_npv_positive * 100}
            label={`Escenarios con valor presente neto positivo: ${pct(sim.share_npv_positive)} (intervalo de confianza de 95 % de esa proporción, por el número de escenarios: ${pct(sim.share_npv_positive_interval[0])} a ${pct(sim.share_npv_positive_interval[1])})`}
            tone={sim.share_npv_positive >= 0.7 ? "accent" : sim.share_npv_positive >= 0.4 ? "amber" : "red"}
          />
          <p className="text-xs text-navy-500 mt-3">
            En {pct(sim.share_owners_npv_positive)} de los escenarios los dueños ganan más que el retorno que exigen.
          </p>
        </Card>
      )}

      {tornado.length > 0 && (
        <Card title="Qué mueve el resultado" subtitle={`Cambio del valor presente neto (${cur}) respecto del caso central cuando una variable toma su valor bajo o su valor alto y el resto queda en el centro. Subir un costo baja el valor: el color indica el valor de la variable, no si el cambio es bueno o malo.`}>
          <div className="overflow-x-auto">
          <div style={{ minWidth: 560, height: 60 + tornado.length * 44 }}>
            <ResponsiveContainer>
              <BarChart data={tornado} layout="vertical" stackOffset="sign" margin={{ left: 40, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" tickFormatter={(v: number) => money(v)} />
                <YAxis type="category" dataKey="driver" width={190} />
                <Tooltip formatter={(v: number) => `${money(v)} ${cur}`} />
                <ReferenceLine x={0} stroke="#0f172a" />
                <Bar dataKey="bajo" name="Valor bajo de la variable" fill="#64748b" stackId="s" />
                <Bar dataKey="alto" name="Valor alto de la variable" fill="#d97706" stackId="s" />
              </BarChart>
            </ResponsiveContainer>
          </div>
          </div>
          <ul className="mt-2 text-xs text-navy-500 space-y-1">
            {plan.sensitivity.map((row) => (
              <li key={row.driver}>{driverLabel(row.driver)}: {decimalComma(row.low)} → {money(row.npv_low)} {cur}; {decimalComma(row.high)} → {money(row.npv_high)} {cur}</li>
            ))}
          </ul>
        </Card>
      )}

      <Card title="Chequeos del plan" subtitle="No aprueban ni reprueban el plan: muestran dónde se aparta de referencias externas o de su propia coherencia. Los que usan una referencia externa citan su fuente, con su título original.">
        <div className="space-y-4">
          {[...notices, ...context].map((c) => (
            <div key={c.code} id={`check-${c.code}`} className={`card p-4 ${c.level === "notice" ? "border-amber-200 bg-amber-50/40" : ""}`}>
              <div className="flex items-center gap-2 mb-1">
                <span className={`badge ${c.level === "notice" ? "bg-amber-50 text-amber-700" : "badge-navy"}`}>
                  {c.level === "notice" ? "atención" : "contexto"}
                </span>
              </div>
              <p className="text-sm text-navy-800">{c.message}</p>
              {c.reference && <p className="text-xs text-navy-500 mt-2 break-words">Fuente: {c.reference}</p>}
            </div>
          ))}
        </div>
      </Card>

      <Card title="Supuestos del país usados" subtitle="Cada valor es un dato con fuente o un supuesto con su razón. Los que cambiaste en el plan aparecen como propios.">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs uppercase text-navy-500 tracking-wider border-b border-navy-100">
                <th className="py-2">Parámetro</th>
                <th className="py-2">Valor</th>
                <th className="py-2">Tipo</th>
                <th className="py-2">Fuente o razón</th>
              </tr>
            </thead>
            <tbody>
              {plan.ledger.map((row) => (
                <tr key={row.name} className="border-b border-navy-50 align-top">
                  <td className="py-2 pr-3">{ledgerLabel(row.name)}</td>
                  <td className="py-2 pr-3 font-mono whitespace-nowrap">{formatNumber(row.value, 4)} <span className="text-navy-400">{row.unit}</span></td>
                  <td className="py-2 pr-3">{row.kind === "fact" ? "dato" : row.kind === "override" ? "propio" : "supuesto"}</td>
                  <td className="py-2 text-xs text-navy-600 break-words">{row.source ?? row.note ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card
        title="Encaje (3 tipos)"
        subtitle="Puntajes heurísticos. Los dos primeros miden lo escrito en el lienzo; el de modelo de negocio, el margen y la cobertura de costos fijos del plan, sin descontar flujos: puede ser alto con un valor presente negativo."
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {fits.map((fit) => (
            <ProgressBar
              key={fit.fit_type}
              value={fit.score}
              label={fit.fit_type === "problem_solution" ? "Problema-Solución" : fit.fit_type === "product_market" ? "Producto-Mercado" : "Modelo de Negocio"}
              tone={fit.score >= 70 ? "accent" : fit.score >= 40 ? "amber" : "red"}
            />
          ))}
        </div>
        <ul className="mt-4 space-y-1 text-xs text-navy-600">
          {(Object.keys(BUSINESS_FIT_PARTS) as (keyof typeof BUSINESS_FIT_PARTS)[]).map((part) => (
            <li key={part}>
              — {BUSINESS_FIT_PARTS[part]}: {formatNumber(100 * plan.metrics.business_model_fit[part], 0)} de 100.
            </li>
          ))}
        </ul>
      </Card>

      <div className="flex justify-between">
        <Link to="/segments" className="btn-ghost">Ajustar el lienzo</Link>
        <Link to="/review" className="btn-secondary">Volver a la revisión</Link>
      </div>
      </div>
    </div>
  );
}
