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

import { Card, ProgressBar, StatTile } from "../ui";
import { CanvasBoard, CHECK_TITLES } from "../CanvasBoard";
import { Tornado } from "../Tornado";
import { MonthlyChart, monthName } from "../MonthlyChart";
import { SolidityPanel } from "../SolidityPanel";
import { count, decimalComma, formatNumber, money } from "../../lib/format";
import { checkMessage } from "../../lib/checkMessages";
import { ledgerLabel, ledgerNote, ledgerValue } from "../../lib/ledger";
import { BUSINESS_FIT_PARTS, type ScoreTile } from "../../lib/fit";
import { computeCanvasFitScores, type BusinessModel } from "../../lib/wizardStore";
import type { PlanEvaluation } from "../../api/client";

interface LocationState {
  plan: PlanEvaluation;
  model: BusinessModel;
}

const pct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined ? "—" : `${formatNumber(v * 100, digits)} %`;

// Driver names as src/core/canvas/analysis.py writes them.
const DRIVER_LABELS: Record<string, string> = {
  "first-year penetration": "Penetración del año 1",
  "yearly growth of customers": "Crecimiento de clientes",
  price: "Precio",
  "variable cost share": "Costo variable",
  payroll: "Nómina",
  "required return of the owners": "Retorno exigido por los dueños",
};
const signed = (v: number) => (v > 0 ? `+${money(v)}` : money(v));

const driverLabel = (name: string) => DRIVER_LABELS[name] ?? name;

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
      <div className="mx-auto max-w-xl border-t border-navy-200 py-16 text-center">
        <p className="text-lg text-navy-700">No hay resultados todavía. Vuelve a la revisión para calcular el plan.</p>
        <Link to="/review" className="btn-primary mt-6">Ir a la revisión</Link>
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
    low: row.npv_low - central,
    high: row.npv_high - central,
  }));
  const checks = plan.checks.map((c) => ({ ...c, message: checkMessage(c, cur, plan.country) }));
  const notices = checks.filter((c) => c.level === "notice");
  const context = checks.filter((c) => c.level === "context");

  return (
    <div className="space-y-10">
      <p className="eyebrow print:hidden">
        paso 11 / 11 · resultados ·{" "}
        <span className="text-accent-600">
          estimación con tus supuestos: no es un avalúo ni una opinión de valor, y no sirve para fines judiciales,
          tributarios, contables ni de garantía
        </span>
      </p>

      <CanvasBoard plan={plan} model={state.model} fits={fits} />

      <div className="print:hidden space-y-12">
      <div className="border-t border-navy-200 pt-10">
        <h1 className="section-title">Plan de {plan.business_name}</h1>
        <p className="section-subtitle">
          {plan.country} · {cur} nominales · año 1 = {plan.assumptions.first_year} · costo de capital {pct(m.wacc, 2)}
        </p>
      </div>

      <div className="grid grid-cols-1 gap-x-10 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
        <StatTile label="Valor presente neto" value={`${money(central)} ${cur}`} hint="Caso central, al costo de capital" />
        <StatTile label="Para los dueños" value={`${money(m.owners_net_present_value)} ${cur}`} hint="Lo que ponen y reciben, a su retorno exigido" />
        <StatTile label="Mayor faltante de caja" value={`${money(m.peak_funding_need)} ${cur}`} hint={m.payback_year ? `El flujo de caja libre acumulado deja de ser negativo en el año ${m.payback_year}` : "El flujo de caja libre acumulado sigue negativo al final del horizonte"} />
        <StatTile
          label="Punto más bajo de la caja, mes a mes"
          value={`${money(m.peak_funding_need_monthly)} ${cur}`}
          hint={
            m.peak_funding_month === 0
              ? "Es la inversión inicial: después de ella la caja no vuelve a caer más"
              : `En el mes ${m.peak_funding_month} (${monthName(plan.monthly.calendar_month[m.peak_funding_month - 1])}); no es menor que el faltante anual`
          }
        />
        <StatTile label="Unidades para cubrir costos fijos" value={m.break_even_units_year1 === null ? "sin margen" : count(Math.ceil(m.break_even_units_year1))} hint={`El caso central vende ${count(m.units_year1)} en el año 1 (${formatNumber(m.units_per_day_year1, 1)} por día)`} />
        <StatTile label="Peso del valor después del horizonte" value={pct(m.terminal_value_share, 0)} hint="Valor presente de lo que llega después del último año, sobre el de todos los flujos desde el año 1: depende de que el negocio siga" />
        <StatTile label="Ponderado por supervivencia" value={m.survival_weighted_npv === null ? "sin dato del país" : `${money(m.survival_weighted_npv)} ${cur}`} hint="Cada año pesa por la parte de empresas nuevas que siguen abiertas" />
      </div>

      <Card title="Caso central, año por año" subtitle={`Montos en ${cur} nominales. El año 0 es la inversión inicial.`}>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-navy-200 text-left font-mono text-2xs font-normal text-navy-500">
                <th className="py-2">Línea</th>
                <th className="py-2 text-right">Año 0</th>
                {years.map((y) => <th key={y} className="py-2 text-right">Año {y}</th>)}
              </tr>
            </thead>
            <tbody className="[font-variant-numeric:tabular-nums]">
              {(
                [
                  ["Unidades vendidas", [null, ...plan.yearly.units], count],
                  ["Ingresos", [null, ...plan.yearly.revenue], money],
                  ["Utilidad operativa", [null, ...plan.yearly.operating_profit], money],
                  ["Inversión en activos", plan.yearly.capital_expenditure, money],
                  ["Flujo de caja libre", plan.yearly.free_cash_flow, money],
                ] as [string, (number | null)[], (v: number) => string][]
              ).map(([label, values, show]) => (
                <tr key={label} className="border-b border-navy-100">
                  <td className="py-2 pr-4 text-navy-600">{label}</td>
                  {values.map((v, i) => (
                    <td key={i} className={`py-2 text-right ${v !== null && v < 0 ? "text-red-600" : ""}`}>{v === null ? "" : show(v)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card
        title="Mes a mes"
        subtitle={`Las ventas de cada año repartidas por mes con la estacionalidad que indicaste y los precios ajustados dentro del año por la inflación esperada. Los meses suman el año; los impuestos, el capital de trabajo y las compras de activos se reparten parejo (el resto, en la nota de abajo). Montos en ${cur} nominales.`}
      >
        <div className="overflow-x-auto">
          <MonthlyChart
            revenue={plan.monthly.revenue}
            cumulativeCash={plan.monthly.cumulative_cash}
            lowMonth={m.peak_funding_month}
            currency={cur}
          />
        </div>
        <div className="mt-6 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-navy-200 text-left font-mono text-2xs font-normal text-navy-500">
                <th className="py-2">Mes del año 1</th>
                <th className="py-2 text-right">Ventas</th>
                <th className="py-2 text-right">Resultado operativo de caja</th>
                <th className="py-2 text-right">Caja acumulada</th>
              </tr>
            </thead>
            <tbody className="[font-variant-numeric:tabular-nums]">
              {plan.monthly.revenue.slice(1, 13).map((r, i) => (
                <tr key={i} className="border-b border-navy-100">
                  <td className="py-2 pr-4 text-navy-600">{i + 1} · {monthName(plan.monthly.calendar_month[i])}</td>
                  <td className="py-2 text-right">{money(r)}</td>
                  <td className={`py-2 text-right ${plan.monthly.operating_cash_flow[i + 1] < 0 ? "text-red-600" : ""}`}>{money(plan.monthly.operating_cash_flow[i + 1])}</td>
                  <td className={`py-2 text-right ${plan.monthly.cumulative_cash[i + 1] < 0 ? "text-red-600" : ""}`}>{money(plan.monthly.cumulative_cash[i + 1])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-navy-500">
          Resultado operativo de caja: ventas menos costos variables, de distribución y fijos, antes de impuestos y de capital de trabajo.
          No incluye clientes que van llegando durante el año (todos los del año están desde su primer mes) ni meses de demora entre
          una venta y su cobro. La estacionalidad cambia el mes de mayor necesidad de caja, no el valor presente neto.
          {sim?.peak_funding_monthly_percentiles && (
            <> En la simulación, el punto más bajo de la caja va de {money(sim.peak_funding_monthly_percentiles.p5)} (percentil 5) a {money(sim.peak_funding_monthly_percentiles.p95)} (percentil 95) {cur}.</>
          )}
        </p>
      </Card>

      <SolidityPanel plan={plan} />

      {sim && (
        <Card title="Rango simulado" subtitle={`Valor presente neto en ${cur}, en ${count(sim.iterations)} escenarios con penetración, crecimiento, precio y plazos de pago al azar dentro de los rangos que diste.`}>
          <div className="overflow-x-auto mb-4">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-navy-200 font-mono text-2xs font-normal text-navy-500">
                  {(["p5", "p25", "p50", "p75", "p95"] as const).map((k) => (
                    <th key={k} className="py-2 px-2 text-right">{k === "p50" ? "Mediana" : `Percentil ${k.slice(1)}`}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="[font-variant-numeric:tabular-nums]">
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
            <Tornado rows={tornado} currency={cur} />
          </div>
          <p className="mt-3 flex gap-5 font-mono text-2xs text-navy-500">
            <span className="inline-flex items-center gap-1.5"><i className="inline-block h-2 w-3 bg-navy-300" /> valor bajo de la variable</span>
            <span className="inline-flex items-center gap-1.5"><i className="inline-block h-2 w-3 bg-navy-900" /> valor alto</span>
          </p>
          <ul className="mt-3 space-y-1 text-xs text-navy-500">
            {plan.sensitivity.map((row) => (
              <li key={row.driver}>{driverLabel(row.driver)}: {decimalComma(row.low)} → {money(row.npv_low)} {cur} ({signed(row.npv_low - central)}); {decimalComma(row.high)} → {money(row.npv_high)} {cur} ({signed(row.npv_high - central)})</li>
            ))}
          </ul>
        </Card>
      )}

      <Card title="Chequeos del plan" subtitle="No aprueban ni reprueban el plan: muestran dónde se aparta de referencias externas o de su propia coherencia. Los que usan una referencia externa citan su fuente, con su título original.">
        <ol className="border-t border-navy-100">
          {[...notices, ...context].map((c) => (
            <li
              key={c.code}
              id={`check-${c.code}`}
              className="grid scroll-mt-8 grid-cols-1 gap-x-6 gap-y-1 border-b border-navy-100 py-4 md:grid-cols-[9rem_minmax(0,1fr)]"
            >
              <span className={`font-mono text-2xs ${c.level === "notice" ? "text-accent-600" : "text-navy-500"}`}>
                {c.level === "notice" ? "atención" : "contexto"}
              </span>
              <div className="min-w-0">
                <p className="text-sm font-medium text-navy-900">{CHECK_TITLES[c.code] ?? c.code}</p>
                <p className="mt-1 text-sm text-navy-700">{c.message}</p>
                {c.reference && <p className="mt-2 break-words font-mono text-2xs leading-relaxed text-navy-500">Fuente: {c.reference}</p>}
              </div>
            </li>
          ))}
        </ol>
      </Card>

      <Card title="Supuestos del país usados" subtitle="Cada valor es un dato con fuente o un supuesto con su razón. Los que cambiaste en el plan aparecen como propios.">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-navy-200 text-left font-mono text-2xs font-normal text-navy-500">
                <th className="py-2">Parámetro</th>
                <th className="py-2">Valor</th>
                <th className="py-2">Tipo</th>
                <th className="py-2">Fuente o razón</th>
              </tr>
            </thead>
            <tbody>
              {plan.ledger.map((row) => (
                <tr key={row.name} className="border-b border-navy-100 align-top">
                  <td className="py-2 pr-4 text-navy-600">{ledgerLabel(row.name)}</td>
                  <td className="py-2 pr-4 text-navy-900">{ledgerValue(row)}</td>
                  <td className="py-2 pr-4 font-mono text-2xs text-navy-500">{row.kind === "fact" ? "dato" : row.kind === "override" ? "propio" : "supuesto"}</td>
                  <td className="py-2 break-words text-xs text-navy-500">{row.source ?? ledgerNote(row.note) ?? ""}</td>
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

      <div className="flex items-center justify-between border-t border-navy-200 pt-6">
        <Link to="/segments" className="btn-ghost">Ajustar el lienzo</Link>
        <Link to="/review" className="btn-secondary">Volver a la revisión</Link>
      </div>
      </div>
    </div>
  );
}
