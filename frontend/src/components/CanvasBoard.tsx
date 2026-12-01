/**
 * The canvas board of the results page: the nine blocks of the Business
 * Model Canvas, each with what the user wrote in the canvas and the figures
 * of the evaluated plan that belong to it, plus the checks that concern it.
 *
 * Which figure sits in which block follows the table "What is asked, and
 * where it goes" of docs/questionnaire.md; Cost structure also repeats the
 * year-1 units, to set them beside the break-even. The canvas and the plan are
 * separate answers today, so every block keeps them under two headings and
 * the amounts are those of the whole plan, never split among the names of
 * the canvas.
 *
 * Layout and block names adapted from the Business Model Canvas, Business
 * Model Foundry AG (Strategyzer), CC BY-SA 3.0 (see THIRD_PARTY.md).
 */

import type { ReactNode } from "react";

import type { PlanCheck, PlanEvaluation } from "../api/client";
import type { ScoreTile } from "../lib/fit";
import { RELATIONSHIP_LABELS, type BusinessModel } from "../lib/wizardStore";
import { checkMessage } from "../lib/checkMessages";
import { decimalComma, formatNumber, money } from "../lib/format";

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

/**
 * Block(s) each check of src/core/canvas/analysis.py concerns. An empty list
 * means the whole plan: the check is shown above the board.
 */
export const CHECK_BLOCKS: Record<string, BlockId[]> = {
  salary_below_minimum_wage: ["resources"],
  inflation_assumed_vs_latest: [],
  first_year_assumed: [],
  required_return_vs_market: [],
  loan_rate_vs_published_rate: [],
  value_mostly_after_the_horizon: [],
  no_margin_per_unit: ["value", "channels", "costs"],
  break_even_above_ceiling: ["revenue", "activities", "costs"],
  break_even: ["costs"],
  capacity_not_stated: ["activities"],
  capacity_binds: ["activities"],
  survival_of_new_firms: [],
  operating_margin_vs_listed_companies: ["costs"],
  first_year_sales_vs_comparable_businesses: ["revenue"],
};

export const CHECK_TITLES: Record<string, string> = {
  salary_below_minimum_wage: "Salario bajo el mínimo",
  inflation_assumed_vs_latest: "Inflación supuesta y última observada",
  first_year_assumed: "Año 1 supuesto",
  required_return_vs_market: "Retorno exigido y mercado",
  loan_rate_vs_published_rate: "Tasa del préstamo y referencia",
  value_mostly_after_the_horizon: "Valor después del horizonte",
  no_margin_per_unit: "Sin margen por unidad",
  break_even_above_ceiling: "Equilibrio sobre el techo",
  break_even: "Punto de equilibrio",
  capacity_not_stated: "Capacidad sin indicar",
  capacity_binds: "La capacidad limita las ventas",
  survival_of_new_firms: "Supervivencia de empresas nuevas",
  operating_margin_vs_listed_companies: "Margen y empresas listadas",
  first_year_sales_vs_comparable_businesses: "Ventas del año 1 y negocios comparables",
};

const BLOCK_TITLES: Record<BlockId, string> = {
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

// Desktop: the canvas grid (10 columns, 3 rows). Phone: one column in reading order.
const BLOCK_PLACE: Record<BlockId, string> = {
  partners: "order-8 lg:order-none lg:col-start-1 lg:col-span-2 lg:row-start-1 lg:row-span-2",
  activities: "order-7 lg:order-none lg:col-start-3 lg:col-span-2 lg:row-start-1",
  resources: "order-6 lg:order-none lg:col-start-3 lg:col-span-2 lg:row-start-2",
  value: "order-2 lg:order-none lg:col-start-5 lg:col-span-2 lg:row-start-1 lg:row-span-2",
  relationships: "order-4 lg:order-none lg:col-start-7 lg:col-span-2 lg:row-start-1",
  channels: "order-3 lg:order-none lg:col-start-7 lg:col-span-2 lg:row-start-2",
  segments: "order-1 lg:order-none lg:col-start-9 lg:col-span-2 lg:row-start-1 lg:row-span-2",
  costs: "order-9 lg:order-none lg:col-start-1 lg:col-span-5 lg:row-start-3",
  revenue: "order-5 lg:order-none lg:col-start-6 lg:col-span-5 lg:row-start-3",
};

const AREA_LABELS: Record<string, string> = { production: "producción", admin: "administración", sales: "ventas" };

const num = formatNumber;
const ratioPct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined ? "—" : `${num(v * 100, digits)} %`;

function names(items: string[], max = 4): string[] {
  const clean = items.map((s) => s.trim()).filter(Boolean);
  return clean.length > max ? [...clean.slice(0, max), `+${clean.length - max} más`] : clean;
}

function Badge({ check }: { check: PlanCheck }) {
  const go = () => document.getElementById(`check-${check.code}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  return (
    <button
      type="button"
      onClick={go}
      title={check.message}
      className={`text-left text-[11px] leading-tight rounded px-1.5 py-0.5 border ${
        check.level === "notice" ? "bg-amber-50 border-amber-300 text-amber-800" : "bg-navy-50 border-navy-200 text-navy-700"
      }`}
    >
      {check.level === "notice" ? "Atención: " : ""}
      {CHECK_TITLES[check.code] ?? check.code}
    </button>
  );
}

function Block({
  id,
  canvas,
  plan,
  checks,
  emptyCanvas = "Sin completar en el lienzo.",
}: {
  id: BlockId;
  canvas: string[] | null;
  plan: ReactNode;
  checks: PlanCheck[];
  emptyCanvas?: string;
}) {
  return (
    <section data-block={id} className={`board-block border border-navy-200 rounded-lg p-3 bg-white flex flex-col gap-2 ${BLOCK_PLACE[id]}`}>
      <h3 className="text-sm font-bold text-navy-900">{BLOCK_TITLES[id]}</h3>
      {canvas !== null && (
        <div>
          <p className="text-[10px] uppercase tracking-wider text-navy-400">En tu lienzo</p>
          {canvas.length ? (
            <ul className="text-xs text-navy-700 space-y-0.5">
              {canvas.map((n) => (
                <li key={n} title={n} className="break-words print:line-clamp-2">— {n}</li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-navy-400 italic">{emptyCanvas}</p>
          )}
        </div>
      )}
      <div>
        <p className="text-[10px] uppercase tracking-wider text-navy-400">En el plan financiero</p>
        <dl className="text-xs text-navy-800 space-y-0.5">{plan}</dl>
      </div>
      {checks.length > 0 && <div className="flex flex-wrap gap-1 mt-auto">{checks.map((c) => <Badge key={c.code} check={c} />)}</div>}
    </section>
  );
}

function Row({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="flex justify-between gap-2">
      <dt className="text-navy-500">{label}</dt>
      <dd className="font-mono text-right">{value}</dd>
    </div>
  );
}

function Tile({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="border border-navy-100 rounded-lg px-3 py-2 bg-white">
      <p className="text-[10px] uppercase tracking-wider text-navy-400">{label}</p>
      <p className="text-base font-bold text-navy-900 font-mono">{value}</p>
      {hint && <p className="text-[11px] text-navy-500 leading-tight">{hint}</p>}
    </div>
  );
}

const FIT_LABELS: Record<string, string> = {
  problem_solution: "Problema-solución",
  product_market: "Producto-mercado",
  business_model: "Modelo de negocio",
};

export function CanvasBoard({ plan, model, fits }: { plan: PlanEvaluation; model: BusinessModel; fits: ScoreTile[] }) {
  const a = model.plan;
  const m = plan.metrics;
  const sim = plan.simulation;
  const cur = plan.currency;
  const allChecks = plan.checks.map((c) => ({ ...c, message: checkMessage(c, cur, plan.country) }));
  const n = plan.yearly.revenue.length;
  const swing = (driver: string) => plan.sensitivity.find((r) => r.driver === driver);
  const priceRow = swing("price");
  const penetrationRow = swing("first-year penetration");
  const checksOf = (block: BlockId) => allChecks.filter((c) => (CHECK_BLOCKS[c.code] ?? []).includes(block));
  const wholePlan = allChecks.filter((c) => (CHECK_BLOCKS[c.code] ?? []).length === 0);
  const headcount = (area: string) => a.staff.filter((r) => r.area === area).reduce((s, r) => s + r.headcount, 0);
  const relationships = model.customer_segments
    .filter((s) => (s.relationships ?? []).length > 0)
    .map((s) => `${s.name}: ${s.relationships.map((r) => RELATIONSHIP_LABELS[r] ?? r).join(", ")}`);
  const range = (d: [number, number]) => (d[0] === d[1] ? `${d[0]} días` : `${d[0]} a ${d[1]} días`);

  return (
    <div className="print-board space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 className="text-lg font-bold text-navy-900">Lienzo financiero de {plan.business_name}</h2>
          <p className="text-xs text-navy-500">
            {plan.country} · {cur} nominales · año 1 = {plan.assumptions.first_year} · horizonte de {n} años
          </p>
        </div>
        <button type="button" className="btn-secondary no-print" onClick={() => window.print()}>
          Imprimir lienzo
        </button>
      </div>

      <div className="board-tiles grid grid-cols-2 lg:grid-cols-4 gap-2">
        <Tile label="Valor presente neto" value={`${money(m.net_present_value)} ${cur}`} hint={`Del proyecto, al costo de capital de ${ratioPct(m.wacc, 2)}`} />
        <Tile label="Para los dueños" value={`${money(m.owners_net_present_value)} ${cur}`} hint="A su retorno exigido" />
        <Tile
          label="Rango simulado (p5 a p95)"
          value={sim ? `${money(sim.npv_percentiles.p5)} a ${money(sim.npv_percentiles.p95)}` : "sin simulación"}
          hint={sim ? `${ratioPct(sim.share_npv_positive, 1)} de los escenarios con valor positivo` : undefined}
        />
        <Tile
          label="Inversión inicial"
          value={`${money(m.initial_outlay)} ${cur}`}
          hint={
            m.initial_outlay < 0
              ? "Negativa: el crédito de proveedores del inicio supera lo que se invierte en activos y capital de trabajo"
              : "Activos y capital de trabajo del inicio"
          }
        />
        {fits.map((f) => (
          <Tile
            key={f.fit_type}
            label={`Encaje ${FIT_LABELS[f.fit_type] ?? f.fit_type}`}
            value={`${num(f.score, 0)} / 100`}
            hint={f.fit_type === "business_model" ? "Puntaje heurístico de las cifras del plan" : "Puntaje heurístico de lo escrito en el lienzo"}
          />
        ))}
      </div>

      {wholePlan.length > 0 && (
        <div className="flex flex-wrap items-center gap-1">
          <span className="text-[11px] text-navy-500">Sobre el plan completo:</span>
          {wholePlan.map((c) => (
            <Badge key={c.code} check={c} />
          ))}
        </div>
      )}

      <div className="board-grid flex flex-col gap-2 lg:grid lg:grid-cols-10 lg:auto-rows-auto">
        <Block
          id="segments"
          canvas={names(model.customer_segments.map((s) => s.name))}
          checks={checksOf("segments")}
          plan={
            <>
              <Row label="Tamaño del segmento" value={money(a.segment_size)} />
              <p className="text-[11px] text-navy-500 break-words print:line-clamp-3">Fuente: {a.segment_source}</p>
            </>
          }
        />
        <Block
          id="value"
          canvas={names(model.value_propositions.map((v) => v.headline || v.description))}
          checks={checksOf("value")}
          plan={
            <>
              <Row label="Precio por unidad" value={`${money(a.price)} ${cur}`} />
              <Row label="Costo variable" value={`${num(a.variable_cost_pct)} % del precio`} />
              <Row label="Compras por cliente al año" value={num(a.purchases_per_customer_per_year)} />
              <Row label="Contribución por unidad" value={`${money(m.unit_margin_year1)} ${cur}`} />
              {priceRow && <Row label={`VPN si el precio varía ${decimalComma(priceRow.low)} / ${decimalComma(priceRow.high)}`} value={`${money(priceRow.npv_low)} a ${money(priceRow.npv_high)}`} />}
              <p className="text-[11px] text-navy-500">Precio del año 1; la contribución descuenta costo variable y distribución.</p>
            </>
          }
        />
        <Block
          id="channels"
          canvas={names(model.channels.map((c) => c.name))}
          checks={checksOf("channels")}
          plan={
            <>
              <Row label="Distribución y comisiones" value={`${num(a.distribution_cost_pct)} % de ventas`} />
              <Row label="Publicidad y comunicación" value={`${money(a.marketing_monthly)} ${cur}/mes`} />
            </>
          }
        />
        <Block
          id="relationships"
          canvas={names(relationships)}
          emptyCanvas="Sin tipos de relación elegidos."
          checks={checksOf("relationships")}
          plan={
            <>
              <Row label="Ventas a crédito" value={`${num(a.credit_sales_pct)} %`} />
              <Row label="Plazo de cobro" value={range(a.receivable_days)} />
            </>
          }
        />
        <Block
          id="revenue"
          canvas={names(model.revenue_streams.map((r) => r.name))}
          checks={checksOf("revenue")}
          plan={
            <>
              <Row label="Penetración del año 1" value={`${num(a.penetration_min_pct, 2)} a ${num(a.penetration_max_pct, 2)} % del segmento`} />
              <Row label="Techo de penetración" value={`${num(a.penetration_ceiling_pct, 2)} %`} />
              <Row label="Crecimiento anual de clientes" value={`${num(a.growth_min_pct)} a ${num(a.growth_max_pct)} % (más probable ${num(a.growth_mode_pct)} %)`} />
              <Row label="Unidades del año 1" value={money(m.units_year1)} />
              <Row label="Ingresos del año 1" value={`${money(plan.yearly.revenue[0])} ${cur}`} />
              <Row label={`Ingresos del año ${n}`} value={`${money(plan.yearly.revenue[n - 1])} ${cur}`} />
              {penetrationRow && (
                <Row label={`VPN si la penetración es ${decimalComma(penetrationRow.low)} / ${decimalComma(penetrationRow.high)}`} value={`${money(penetrationRow.npv_low)} a ${money(penetrationRow.npv_high)}`} />
              )}
              <p className="text-[11px] text-navy-500">Caso central; los ingresos son del negocio completo.</p>
            </>
          }
        />
        <Block
          id="resources"
          canvas={names(model.key_resources.map((r) => r.name))}
          checks={checksOf("resources")}
          plan={
            <>
              <Row label="Activos comprados al inicio" value={`${money(plan.yearly.capital_expenditure[0])} ${cur}`} />
              {(["production", "admin", "sales"] as const).map((area) => (
                <Row
                  key={area}
                  label={`Personas de ${AREA_LABELS[area]} (${headcount(area)})`}
                  value={`${money(m.payroll_year1[area] ?? 0)} ${cur}`}
                />
              ))}
              <p className="text-[11px] text-navy-500">Nómina del año 1 con cargas del empleador; entre paréntesis, personas.</p>
            </>
          }
        />
        <Block
          id="activities"
          canvas={names(model.key_activities.map((k) => k.name))}
          checks={checksOf("activities")}
          plan={
            <>
              <Row label="Capacidad" value={a.capacity_units_per_year > 0 ? `${money(a.capacity_units_per_year)} unidades/año` : "sin indicar"} />
              <Row label="Administración" value={`${money(a.admin_monthly)} ${cur}/mes`} />
              <Row label="Otros gastos de venta" value={`${money(a.sales_monthly)} ${cur}/mes`} />
            </>
          }
        />
        <Block
          id="partners"
          canvas={names(model.key_partners.map((p) => p.name))}
          checks={checksOf("partners")}
          plan={
            <>
              <Row label="Compras a crédito" value={`${num(a.credit_purchases_pct)} % del costo variable`} />
              <Row label="Plazo de pago" value={range(a.payable_days)} />
              <Row label="Inventario" value={range(a.inventory_days)} />
            </>
          }
        />
        <Block
          id="costs"
          canvas={null}
          checks={checksOf("costs")}
          plan={
            <>
              <Row
                label="Unidades para cubrir costos fijos (año 1)"
                value={m.break_even_units_year1 === null ? "sin margen" : money(Math.ceil(m.break_even_units_year1))}
              />
              <Row label="Unidades del caso central (año 1)" value={money(m.units_year1)} />
              <Row label={`Margen operativo del año ${n}`} value={ratioPct(m.operating_margin_last_year)} />
              <p className="text-[11px] text-navy-500">
                Resulta de los bloques de arriba y de los datos del país: costos fijos con nómina y depreciación.
              </p>
            </>
          }
        />
      </div>

      <p className="text-[11px] text-amber-900">
        Estimación indicativa construida con los supuestos del emprendedor. No es un avalúo ni una opinión de valor, y no
        sirve para fines judiciales, tributarios, contables ni de garantía.
      </p>
      <p className="text-[11px] text-navy-500">
        Los montos son del plan completo: no se reparten entre los nombres del lienzo. Las etiquetas son chequeos, no
        veredictos; su detalle y su fuente están en la página de resultados y, al imprimir, en la hoja siguiente. Lienzo
        adaptado del Business Model Canvas de Business Model Foundry AG (Strategyzer), licencia{" "}
        <a className="underline" href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>.
      </p>

      {allChecks.length > 0 && (
        <div className="hidden print:block print-checks">
          <h3 className="text-sm font-bold text-navy-900 mb-2">Chequeos del plan</h3>
          <ol className="space-y-1.5 text-[11px] text-navy-800">
            {allChecks.map((c) => (
              <li key={c.code}>
                <span className="font-semibold">
                  {c.level === "notice" ? "Atención · " : ""}
                  {CHECK_TITLES[c.code] ?? c.code}:
                </span>{" "}
                {c.message}
                {c.reference && <span className="text-navy-500"> Fuente: {c.reference}</span>}
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}
