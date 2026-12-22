/**
 * "Solidez del plan": the charts of SolidityCharts with a table under each,
 * and plain-language notes on how to read them.
 */

import type { PlanEvaluation } from "../api/client";
import { formatNumber, money } from "../lib/format";
import {
  AmortizationChart,
  COST_KEYS,
  COST_LABELS,
  CostStructureChart,
  InflationChart,
  ValueChart,
  shiftLabel,
} from "./SolidityCharts";
import { Card } from "./ui";

const pct = (v: number | null, digits = 1) => (v === null ? "—" : `${formatNumber(v * 100, digits)} %`);
const times = (v: number | null) => (v === null ? "—" : `${formatNumber(v, 2)} veces`);
const neg = (v: number | null | undefined) => (v !== null && v !== undefined && v < 0 ? "text-red-600" : "");

function Table({ head, children }: { head: string[]; children: React.ReactNode }) {
  return (
    <div className="mt-6 overflow-x-auto">
      <table className="w-full min-w-[520px] text-sm">
        <thead>
          <tr className="border-b border-navy-200 text-left font-mono text-2xs font-normal text-navy-500">
            {head.map((h, i) => (
              <th key={h} className={`py-2 ${i === 0 ? "" : "text-right"}`}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody className="[font-variant-numeric:tabular-nums]">{children}</tbody>
      </table>
    </div>
  );
}

const Cell = ({ children, tone }: { children: React.ReactNode; tone?: string }) => (
  <td className={`whitespace-nowrap py-2 pl-3 text-right ${tone ?? ""}`}>{children}</td>
);

export function SolidityPanel({ plan }: { plan: PlanEvaluation }) {
  const s = plan.solidity;
  const cur = plan.currency;
  const n = plan.yearly.revenue.length;
  const years = Array.from({ length: n }, (_, i) => i + 1);
  const hasLoan = s.loan.disbursed > 0;
  const central = s.inflation.find((r) => r.shift === 0);

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-2xl font-medium text-navy-900">Solidez del plan</h2>
        <p className="mt-2 max-w-2xl text-sm text-navy-600">
          Lo que el plan dice de sí mismo: cómo se paga el crédito, a dónde va el dinero de las ventas, cuánto vale el negocio
          con el tiempo y qué pasa si la inflación es distinta de la esperada. Montos en {cur} nominales, salvo donde se diga
          «precios del año 1».
        </p>
      </div>

      <Card
        title="Crédito: capital, intereses y cuota"
        subtitle={hasLoan ? `Préstamo de ${money(s.loan.disbursed)} ${cur} a ${formatNumber(s.loan.rate * 100, 2)} % efectivo anual, con cuota fija durante el horizonte.` : undefined}
      >
        {hasLoan ? (
          <>
            <div className="overflow-x-auto">
              <AmortizationChart loan={s.loan} currency={cur} />
            </div>
            <Table head={["Año", "Cuota", "Capital", "Intereses", "Saldo al final"]}>
              {years.map((t) => (
                <tr key={t} className="border-b border-navy-100">
                  <td className="py-2 pr-4 text-navy-600">{t}</td>
                  <Cell>{money(s.loan.payment[t - 1])}</Cell>
                  <Cell>{money(s.loan.principal[t - 1])}</Cell>
                  <Cell>{money(s.loan.interest[t - 1])}</Cell>
                  <Cell>{money(s.loan.balance[t])}</Cell>
                </tr>
              ))}
            </Table>
            <p className="mt-3 text-xs text-navy-500">
              La cuota es igual todos los años. Al principio pesa más el interés porque el saldo es alto (si el crédito no cobra interés, todo es capital); con los años pesa más el capital. Los intereses pueden bajar el impuesto cuando hay utilidad; el capital no.
            </p>
          </>
        ) : (
          <p className="text-sm text-navy-600">El plan no usa crédito: la inversión inicial sale del dinero de los dueños (el capital de trabajo puede financiarse en parte con proveedores).</p>
        )}
      </Card>

      <Card
        title="A dónde va el dinero de las ventas"
        subtitle="Cada barra reparte los costos del año por línea. Si queda por debajo de la línea punteada (las ventas), la diferencia es la utilidad neta y el año gana; si la pasa, el año pierde."
      >
        <div className="overflow-x-auto">
          <CostStructureChart costs={s.costs} revenue={plan.yearly.revenue} currency={cur} />
        </div>
        <Table head={["Línea", ...years.map((t) => `Año ${t}`)]}>
          <tr className="border-b border-navy-100">
            <td className="py-2 pr-4 text-navy-600">Ventas</td>
            {years.map((t) => <Cell key={t}>{money(plan.yearly.revenue[t - 1])}</Cell>)}
          </tr>
          {COST_KEYS.map((k) => (
            <tr key={k} className="border-b border-navy-100">
              <td className="py-2 pr-4 text-navy-600">{COST_LABELS[k]}</td>
              {years.map((t) => <Cell key={t}>{money(s.costs[k][t - 1])}</Cell>)}
            </tr>
          ))}
          <tr className="border-b border-navy-100">
            <td className="py-2 pr-4 text-navy-900">Utilidad neta</td>
            {years.map((t) => <Cell key={t} tone={neg(s.costs.net_income[t - 1])}>{money(s.costs.net_income[t - 1])}</Cell>)}
          </tr>
        </Table>
      </Card>

      <Card
        title="Valor del negocio en el tiempo"
        subtitle="Lo que valen, al cierre de cada año, los flujos que vienen después, descontados al costo de capital (incluye el valor después del último año). La línea punteada le quita el efecto de que los precios suben."
      >
        <div className="overflow-x-auto">
          <ValueChart value={s.value} currency={cur} />
        </div>
        <Table head={["Cierre del año", "Valor del negocio", "En precios del año 1", "Índice de precios", "Valor para los dueños"]}>
          {s.value.business.map((v, t) => (
            <tr key={t} className="border-b border-navy-100">
              <td className="py-2 pr-4 text-navy-600">{t === 0 ? "Hoy (año 0)" : t}</td>
              <Cell>{money(v)}</Cell>
              <Cell>{money(s.value.business_real[t])}</Cell>
              <Cell>{formatNumber(s.value.price_index[t], 3)}</Cell>
              <Cell>{money(s.value.owners[t])}</Cell>
            </tr>
          ))}
        </Table>
        <p className="mt-3 text-xs text-navy-500">
          Si la cifra a precios de cada año sube pero la de precios del año 1 se queda quieta, el negocio solo crece con los
          precios y no en volumen. Valor para los dueños = valor del negocio menos lo que aún se debe del crédito. El índice de
          precios es 1 en el año 1 y sube con la inflación esperada de cada año.
        </p>
      </Card>

      {s.inflation.length > 1 && (
        <Card
          title="Qué pasa si la inflación es distinta"
          subtitle="Valor presente neto del caso central si la inflación de cada año fuera unos puntos más alta o más baja que la esperada."
        >
          <div className="overflow-x-auto">
            <InflationChart rows={s.inflation} currency={cur} />
          </div>
          <Table head={["Cambio de la inflación", "Inflación promedio", "Con tus tasas", "Con tasas ajustadas"]}>
            {s.inflation.map((r) => (
              <tr key={r.shift} className={`border-b border-navy-100 ${r.shift === 0 ? "text-navy-900" : ""}`}>
                <td className="py-2 pr-4 text-navy-600">{r.shift === 0 ? "Esperada (caso central)" : shiftLabel(r.shift)}</td>
                <Cell>{pct(r.average_inflation, 1)}</Cell>
                <Cell tone={neg(r.npv_rates_as_stated)}>{money(r.npv_rates_as_stated)}</Cell>
                <Cell tone={neg(r.npv_rates_adjusted)}>{r.npv_rates_adjusted === null ? "—" : money(r.npv_rates_adjusted)}</Cell>
              </tr>
            ))}
          </Table>
          <p className="mt-3 text-xs text-navy-500">
            «Con tus tasas» deja el retorno que exigen los dueños y la tasa del crédito como los indicaste: los flujos se
            mueven con la inflación pero el descuento no. Cuando las ventas se indexan más que los costos, la inflación alta
            parece mejorar el valor, y si los costos pesan más, lo empeora; en cualquier caso es un efecto aritmético, no una
            ganancia ni una pérdida real. «Con tasas ajustadas» mueve esas dos tasas con la inflación, como lo harían un
            prestamista o un dueño al exigir su retorno, y deja ver lo que queda: lo que no se reajusta con los precios (los
            flujos del año 1, que se mantienen a los precios que indicaste, y las partidas sin indexar como los impuestos
            sobre la utilidad nominal y la depreciación de activos que se reponen con retraso). Si una tasa ajustada saldría
            de lo que la herramienta acepta (por ejemplo, un crédito sin interés con menos inflación), esa celda se muestra
            con «—».
            {central && " El caso central es el mismo en las dos columnas."}
          </p>
        </Card>
      )}

      <Card title="Indicadores de solidez" subtitle="Márgenes sobre las ventas y dos medidas de cuánta holgura queda frente al crédito.">
        <Table head={["Indicador", ...years.map((t) => `Año ${t}`)]}>
          {(
            [
              ["Margen bruto", s.ratios.gross_margin, pct],
              ["Margen operativo", s.ratios.operating_margin, pct],
              ["Margen neto", s.ratios.net_margin, pct],
              ["Cobertura de intereses", s.ratios.interest_coverage, times],
              ["Cobertura de la cuota", s.ratios.debt_service_coverage, times],
            ] as [string, (number | null)[], (v: number | null) => string][]
          ).map(([label, values, show]) => (
            <tr key={label} className="border-b border-navy-100">
              <td className="py-2 pr-4 text-navy-600">{label}</td>
              {values.map((v, i) => <Cell key={i} tone={neg(v)}>{show(v)}</Cell>)}
            </tr>
          ))}
        </Table>
        <dl className="mt-4 grid gap-x-8 gap-y-2 text-xs text-navy-500 md:grid-cols-2">
          <div><dt className="inline text-navy-700">Margen bruto: </dt><dd className="inline">ventas menos el costo variable de lo vendido, salarios de producción y su depreciación, sobre las ventas.</dd></div>
          <div><dt className="inline text-navy-700">Margen operativo: </dt><dd className="inline">utilidad operativa (antes de intereses e impuestos) sobre las ventas.</dd></div>
          <div><dt className="inline text-navy-700">Margen neto: </dt><dd className="inline">utilidad neta, ya con intereses e impuestos, sobre las ventas.</dd></div>
          <div><dt className="inline text-navy-700">Cobertura de intereses: </dt><dd className="inline">utilidad operativa dividida por los intereses del año. Menos de 1 es que no los cubre.</dd></div>
          <div><dt className="inline text-navy-700">Cobertura de la cuota: </dt><dd className="inline">caja del año antes de pagar el crédito (utilidad operativa más depreciación, menos los impuestos del año y el capital de trabajo que el negocio necesita) dividida por la cuota. En el último año no se cuenta la recuperación del capital de trabajo, porque el negocio sigue. Menos de 1 es que la caja del año no alcanza para pagarla.</dd></div>
        </dl>
        <p className="mt-3 text-xs text-navy-500">Sin crédito no hay coberturas («—»). Un año sin ventas no tiene margen.</p>
      </Card>
    </div>
  );
}
