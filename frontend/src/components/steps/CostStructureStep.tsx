/**
 * Step 8 — Cost structure and financing.
 *
 * The cost structure is not asked: it follows from the answers of the
 * earlier blocks, and this step lists them with the step that edits each.
 * Then the questions that belong to no block: reference industry, calendar
 * year of year 1, and financing.
 */

import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";

import { api } from "../../api/client";
import { money, formatNumber } from "../../lib/format";
import { planProblems } from "../../lib/plan";
import { useWizard } from "../../lib/wizardStore";
import { usePlan } from "../planFields";
import { Card, NumberField, StepHeader, WizardFooter } from "../ui";
import type { StepProps } from "./WelcomeStep";

export function CostStructureStep({ goNext, goBack }: StepProps) {
  const { state, dispatch } = useWizard();
  const { plan, set, currency } = usePlan();
  const industries = useQuery({ queryKey: ["canvas-industries"], queryFn: api.listIndustries, retry: 0 });
  const problems = useMemo(() => planProblems(plan), [plan]);
  // The year is stored only once it has four digits, so "20" on the way to "2028" never reaches the plan.
  const [yearText, setYearText] = useState(plan.first_year ? String(plan.first_year) : "");
  const yearIncomplete = yearText !== "" && !/^\d{4}$/.test(yearText);

  const contribution = plan.price * (1 - plan.variable_cost_pct / 100 - plan.distribution_cost_pct / 100);
  const payroll = plan.staff.reduce((s, r) => s + r.headcount * r.monthly_salary, 0);
  const assets = plan.assets.reduce((s, a) => s + a.quantity * a.unit_cost, 0);
  const rows: { label: string; value: string; where: string }[] = [
    { label: "Costo variable", value: `${formatNumber(plan.variable_cost_pct)} % del precio`, where: "paso 3, Propuesta de valor" },
    { label: "Distribución y comisiones", value: `${formatNumber(plan.distribution_cost_pct)} % de las ventas`, where: "paso 4, Canales" },
    { label: "Contribución por unidad", value: `${money(contribution)} ${currency}`, where: "precio menos los dos porcentajes anteriores" },
    { label: "Nómina al mes", value: `${money(payroll)} ${currency}`, where: "paso 7, Recursos clave (salario bruto: el motor suma los aportes y prestaciones del empleador)" },
    { label: "Gastos de administración al mes", value: `${money(plan.admin_monthly)} ${currency}`, where: "paso 7, Actividades clave" },
    { label: "Otros gastos de venta al mes", value: `${money(plan.sales_monthly)} ${currency}`, where: "paso 7, Actividades clave" },
    { label: "Publicidad y comunicación al mes", value: `${money(plan.marketing_monthly)} ${currency}`, where: "paso 4, Canales" },
    { label: "Activos que compras al empezar", value: `${money(assets)} ${currency}`, where: "paso 7, Recursos clave" },
  ];

  return (
    <div>
      <StepHeader
        step={8}
        total={11}
        title="Estructura de costos y financiación"
        subtitle={`Los costos salen de lo que respondiste en los bloques anteriores. Todo en ${currency}, a precios del año 1; desde el año 2 el motor ajusta precios, salarios y gastos por la inflación esperada de cada año.`}
      />

      <Card className="mb-6" title="Estructura de costos" subtitle="Lo que escribiste, antes de aportes y prestaciones del empleador, impuestos e inflación. La depreciación de los activos también es un costo fijo: el motor la calcula con la vida útil fiscal del país. Para cambiar un valor, vuelve al paso que se indica.">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <tbody>
              {rows.map((r) => (
                <tr key={r.label} className="border-b border-navy-100 last:border-0">
                  <td className="py-2 pr-4 text-navy-700">{r.label}</td>
                  <td className="py-2 pr-4 font-mono text-navy-900 whitespace-nowrap text-right">{r.value}</td>
                  <td className="py-2 text-xs text-navy-500">{r.where}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="mb-6" title="Supuestos del plan">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <label className="label">Industria de referencia (Damodaran)</label>
            <select
              className="input"
              value={state.industry}
              onChange={(e) => dispatch({ type: "SET_IDENTITY", payload: { ...state, industry: e.target.value } })}
            >
              <option value="">Sin industria</option>
              {(industries.data ?? []).map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
            <p className="mt-1 text-xs text-navy-500">
              Permite comparar tu retorno exigido con el de un inversionista diversificado y tu margen con el de
              empresas listadas del sector.
            </p>
          </div>
          <div>
            <label className="label">Año calendario del año 1</label>
            <input
              type="text"
              inputMode="numeric"
              className="input"
              placeholder="Vacío: el año siguiente a la revisión de los datos del país"
              value={yearText}
              onChange={(e) => {
                const text = e.target.value.trim();
                setYearText(text);
                if (text === "") set({ first_year: null });
                else if (/^\d{4}$/.test(text)) set({ first_year: Number(text) });
              }}
            />
            <p className={`mt-1 text-xs ${yearIncomplete ? "text-red-600" : "text-navy-500"}`}>
              {yearIncomplete
                ? `Escribe un año de cuatro cifras; mientras tanto el plan usa ${plan.first_year ?? "el año por defecto"}.`
                : "De 2000 a 2100. Ordena la inflación esperada y los impuestos por año."}
            </p>
          </div>
        </div>
      </Card>

      <Card className="mb-6" title="Financiación" subtitle="No es un bloque del lienzo: cómo se paga la inversión inicial. Tasas efectivas anuales en la moneda local.">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <NumberField label="Deuda" value={plan.debt_pct} min={0} max={99} onChange={(v) => set({ debt_pct: v })} suffix="% de la inversión" />
          <NumberField label="Tasa del préstamo" value={plan.loan_rate_pct} min={0} step={0.5} onChange={(v) => set({ loan_rate_pct: v })} suffix="% e.a." />
          <NumberField label="Retorno que exiges como dueño" value={plan.required_return_pct} min={0} step={0.5} onChange={(v) => set({ required_return_pct: v })} suffix="% e.a." hint="El resultado lo compara con el de un inversionista diversificado." />
        </div>
      </Card>

      {problems.length > 0 && (
        <div className="card p-4 mb-6 border-amber-200 bg-amber-50/40">
          <p className="text-sm font-semibold text-amber-800 mb-2">Antes de calcular:</p>
          <ul className="text-sm text-amber-800 space-y-1">
            {problems.map((p) => <li key={p}>— {p}</li>)}
          </ul>
        </div>
      )}

      <WizardFooter onBack={goBack} onNext={goNext} />
    </div>
  );
}
